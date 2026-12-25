import { logoFailed, useLogo } from "./brand";
import Icon from "./Icon";

// On a blue background the logo stands on a white tile, so that a logo of any colour can be seen.
export default function SchoolLogo({ size, tile = false }: { size: number; tile?: boolean }) {
  const logo = useLogo();
  if (!logo) return <Icon name="cap" size={size} />;
  return <img className={tile ? "school-logo on-tile" : "school-logo"} src={logo} width={size} height={size} alt="" onError={logoFailed} />;
}
