// Turns photos of written work into a clean PDF. Everything here happens on the
// child's own device: the photos are never sent anywhere, only the finished PDF.

export type Point = { x: number; y: number }; // 0 to 1, so it works at any size
export type Corners = [Point, Point, Point, Point]; // top left, top right, bottom right, bottom left
export type ScannedPage = { blob: Blob; width: number; height: number };

const PHOTO_SIZE = 2200; // longest side kept from a photo, in pixels
const PAGE_SIZE = 1800; // longest side of a finished page

export const wholePhoto: Corners = [{ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 1, y: 1 }, { x: 0, y: 1 }];

function newCanvas(width: number, height: number) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width));
  canvas.height = Math.max(1, Math.round(height));
  const pen = canvas.getContext("2d", { willReadFrequently: true });
  if (!pen) throw new Error("This browser can't scan photos. Try Chrome.");
  return { canvas, pen };
}

function toJpeg(canvas: HTMLCanvasElement, quality: number) {
  return new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("The photo could not be saved."))), "image/jpeg", quality),
  );
}

// Shrinks a photo so it fits in memory. This also removes hidden details such as
// the GPS location that phones store inside photos.
export async function loadPhoto(file: Blob): Promise<Blob> {
  let image: ImageBitmap;
  try {
    image = await createImageBitmap(file);
  } catch {
    throw new Error("This photo could not be read. Use a JPG or PNG photo.");
  }
  const scale = Math.min(1, PHOTO_SIZE / Math.max(image.width, image.height));
  const { canvas, pen } = newCanvas(image.width * scale, image.height * scale);
  pen.drawImage(image, 0, 0, canvas.width, canvas.height);
  image.close();
  return toJpeg(canvas, 0.92);
}

// The maths that maps a flat page onto the four corners in the photo.
function pageToPhoto([a, b, c, d]: Corners) {
  const dx1 = b.x - c.x, dx2 = d.x - c.x, sx = a.x - b.x + c.x - d.x;
  const dy1 = b.y - c.y, dy2 = d.y - c.y, sy = a.y - b.y + c.y - d.y;
  const size = dx1 * dy2 - dx2 * dy1;
  const g = (sx * dy2 - dx2 * sy) / size;
  const h = (dx1 * sy - sx * dy1) / size;
  return (u: number, v: number): Point => {
    const w = g * u + h * v + 1;
    return {
      x: ((b.x - a.x + g * b.x) * u + (d.x - a.x + h * d.x) * v + a.x) / w,
      y: ((b.y - a.y + g * b.y) * u + (d.y - a.y + h * d.y) * v + a.y) / w,
    };
  };
}

// The corners must make a proper four-sided shape, or the page can't be straightened.
export function cornersAreValid(corners: Corners) {
  return corners.every((p, i) => {
    const q = corners[(i + 1) % 4], r = corners[(i + 2) % 4];
    return (q.x - p.x) * (r.y - q.y) - (q.y - p.y) * (r.x - q.x) > 0.005;
  });
}

function straighten(photo: ImageData, corners: Corners): ImageData {
  const { width: w, height: h, data: from } = photo;
  const [a, b, c, d] = corners.map((p) => ({ x: p.x * (w - 1), y: p.y * (h - 1) })) as Corners;
  const length = (p: Point, q: Point) => Math.hypot(p.x - q.x, p.y - q.y);
  let width = Math.max(length(a, b), length(d, c));
  let height = Math.max(length(a, d), length(b, c));
  const scale = Math.min(1, PAGE_SIZE / Math.max(width, height));
  width = Math.max(2, Math.round(width * scale));
  height = Math.max(2, Math.round(height * scale));

  const page = new ImageData(width, height);
  const to = page.data;
  const find = pageToPhoto([a, b, c, d]);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const p = find(x / (width - 1), y / (height - 1));
      const px = Math.min(w - 1, Math.max(0, p.x)), py = Math.min(h - 1, Math.max(0, p.y));
      const x0 = Math.floor(px), y0 = Math.floor(py);
      const x1 = Math.min(w - 1, x0 + 1), y1 = Math.min(h - 1, y0 + 1);
      const fx = px - x0, fy = py - y0;
      const at = (y * width + x) * 4;
      // Blend the four nearest photo dots, so the writing stays smooth.
      for (let k = 0; k < 3; k++) {
        const top = from[(y0 * w + x0) * 4 + k] * (1 - fx) + from[(y0 * w + x1) * 4 + k] * fx;
        const low = from[(y1 * w + x0) * 4 + k] * (1 - fx) + from[(y1 * w + x1) * 4 + k] * fx;
        to[at + k] = top * (1 - fy) + low * fy;
      }
      to[at + 3] = 255;
    }
  }
  return page;
}

// Makes the paper white and the writing dark, even when part of it was in shadow.
// It measures how bright the paper is in each small square, then evens that out.
function cleanUp(page: ImageData) {
  const { width, height, data } = page;
  const square = Math.max(16, Math.round(Math.max(width, height) / 40));
  const cols = Math.ceil(width / square), rows = Math.ceil(height / square);
  let paper = new Float32Array(cols * rows);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const seen: number[] = [];
      for (let y = r * square; y < Math.min(height, (r + 1) * square); y += 3) {
        for (let x = c * square; x < Math.min(width, (c + 1) * square); x += 3) {
          const i = (y * width + x) * 4;
          seen.push(0.3 * data[i] + 0.59 * data[i + 1] + 0.11 * data[i + 2]);
        }
      }
      seen.sort((m, n) => m - n);
      paper[r * cols + c] = Math.max(40, seen[Math.floor(seen.length * 0.8)] ?? 255);
    }
  }
  // Anything much darker than the brightest paper is the table, not paper in shadow.
  // Leave it dark instead of brightening it.
  const brightest = Math.max(...paper);
  paper = paper.map((light) => (light < brightest * 0.38 ? brightest : light));
  // Smooth the measurements, so no squares show in the result.
  for (let pass = 0; pass < 2; pass++) {
    const smooth = new Float32Array(paper.length);
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        let sum = 0, count = 0;
        for (let y = Math.max(0, r - 1); y <= Math.min(rows - 1, r + 1); y++) {
          for (let x = Math.max(0, c - 1); x <= Math.min(cols - 1, c + 1); x++) {
            sum += paper[y * cols + x];
            count++;
          }
        }
        smooth[r * cols + c] = sum / count;
      }
    }
    paper = smooth;
  }
  for (let y = 0; y < height; y++) {
    const gy = Math.min(rows - 1, Math.max(0, y / square - 0.5));
    const r0 = Math.floor(gy), r1 = Math.min(rows - 1, r0 + 1), fy = gy - r0;
    for (let x = 0; x < width; x++) {
      const gx = Math.min(cols - 1, Math.max(0, x / square - 0.5));
      const c0 = Math.floor(gx), c1 = Math.min(cols - 1, c0 + 1), fx = gx - c0;
      const light =
        (paper[r0 * cols + c0] * (1 - fx) + paper[r0 * cols + c1] * fx) * (1 - fy) +
        (paper[r1 * cols + c0] * (1 - fx) + paper[r1 * cols + c1] * fx) * fy;
      const i = (y * width + x) * 4;
      for (let k = 0; k < 3; k++) {
        const share = data[i + k] / light; // 1 means as bright as the paper
        data[i + k] = 255 * Math.min(1, Math.max(0, (share - 0.25) / 0.65));
      }
    }
  }
}

export async function scanPage(photo: Blob, corners: Corners, clean: boolean): Promise<ScannedPage> {
  const image = await createImageBitmap(photo);
  const source = newCanvas(image.width, image.height);
  source.pen.drawImage(image, 0, 0);
  image.close();
  const page = straighten(
    source.pen.getImageData(0, 0, source.canvas.width, source.canvas.height),
    corners,
  );
  if (clean) cleanUp(page);
  const result = newCanvas(page.width, page.height);
  result.pen.putImageData(page, 0, 0);
  return { blob: await toJpeg(result.canvas, 0.75), width: page.width, height: page.height };
}

// Writes a PDF by hand: one A4 page for each scanned page. A PDF is a list of
// numbered objects, followed by a table saying where each object starts.
export function makePdf(pages: ScannedPage[]): Blob {
  const parts: BlobPart[] = [];
  const starts: number[] = [];
  let size = 0;
  const add = (part: string | Blob) => {
    parts.push(part);
    size += typeof part === "string" ? part.length : part.size;
  };
  const addObject = (body: string, data?: Blob | string) => {
    starts.push(size);
    add(`${starts.length} 0 obj\n${body}\n`);
    if (data !== undefined) {
      add("stream\n");
      add(data);
      add("\nendstream\n");
    }
    add("endobj\n");
  };

  add("%PDF-1.4\n");
  addObject("<< /Type /Catalog /Pages 2 0 R >>");
  const list = pages.map((_, i) => `${3 + i * 3} 0 R`).join(" ");
  addObject(`<< /Type /Pages /Kids [${list}] /Count ${pages.length} >>`);

  pages.forEach((page, i) => {
    const wide = page.width > page.height;
    const paperWidth = wide ? 842 : 595, paperHeight = wide ? 595 : 842; // A4
    const scale = Math.min(paperWidth / page.width, paperHeight / page.height);
    const w = page.width * scale, h = page.height * scale;
    const x = (paperWidth - w) / 2, y = (paperHeight - h) / 2;
    const draw = `q ${w.toFixed(2)} 0 0 ${h.toFixed(2)} ${x.toFixed(2)} ${y.toFixed(2)} cm /Photo Do Q`;
    const id = 3 + i * 3;
    addObject(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${paperWidth} ${paperHeight}] ` +
        `/Resources << /XObject << /Photo ${id + 2} 0 R >> >> /Contents ${id + 1} 0 R >>`,
    );
    addObject(`<< /Length ${draw.length} >>`, draw);
    addObject(
      `<< /Type /XObject /Subtype /Image /Width ${page.width} /Height ${page.height} ` +
        `/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${page.blob.size} >>`,
      page.blob,
    );
  });

  const table = size;
  const rows = starts.map((s) => `${String(s).padStart(10, "0")} 00000 n \n`).join("");
  add(`xref\n0 ${starts.length + 1}\n0000000000 65535 f \n${rows}`);
  add(`trailer\n<< /Size ${starts.length + 1} /Root 1 0 R >>\nstartxref\n${table}\n%%EOF\n`);
  return new Blob(parts, { type: "application/pdf" });
}
