// The picture on the login page: a school compound in the morning.
export default function SchoolScene() {
  const windows = [118, 158, 262, 302, 406, 446];
  return (
    <svg className="scene" viewBox="0 0 640 300" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      <circle cx="470" cy="92" r="34" fill="#ffd27a" />
      {/* hills */}
      <path d="M0 190 Q90 118 200 168 T400 150 T640 172 V300 H0z" fill="#3f86ee" />
      <path d="M0 214 Q150 164 320 200 T640 196 V300 H0z" fill="#2b70dd" />
      <path d="M0 246 Q320 226 640 246 V300 H0z" fill="#1c9a62" />

      {/* classrooms */}
      <rect x="98" y="172" width="392" height="80" fill="#fff" />
      <rect x="98" y="228" width="392" height="24" fill="#d7e5fc" />
      <path d="M80 174 L112 138 H476 L508 174z" fill="#123f94" />
      <path d="M160 138 L148 174 M220 138 L212 174 M280 138 L278 174 M340 138 L344 174 M400 138 L408 174" stroke="#2a59b5" strokeWidth="2" />
      {windows.map((x) => (
        <g key={x}>
          <rect x={x} y="190" width="28" height="26" fill="#8fbcfb" />
          <path d={`M${x + 14} 190 V216 M${x} 203 H${x + 28}`} stroke="#fff" strokeWidth="2" />
        </g>
      ))}
      {[210, 354].map((x) => (
        <g key={x}>
          <rect x={x} y="188" width="32" height="64" fill="#e59a12" />
          <circle cx={x + 26} cy="222" r="2" fill="#7a4c00" />
        </g>
      ))}

      {/* path from the doors */}
      <path d="M296 252 H330 L400 300 H250z" fill="#f1d9ae" />

      {/* flagpole */}
      <path d="M548 254 V92" stroke="#fff" strokeWidth="4" strokeLinecap="round" />
      <g className="flag">
        <rect x="550" y="94" width="54" height="36" fill="#fff" />
        <rect x="550" y="94" width="54" height="10" fill="#1b1b1b" />
        <rect x="550" y="106" width="54" height="12" fill="#c8202f" />
        <rect x="550" y="120" width="54" height="10" fill="#0b6b3a" />
        <ellipse cx="577" cy="112" rx="6" ry="13" fill="#c8202f" stroke="#fff" strokeWidth="1.5" />
      </g>

      {/* acacia trees */}
      <path d="M44 256 L48 196 M48 214 L28 188 M48 210 L70 186" stroke="#6b4a2b" strokeWidth="5" strokeLinecap="round" />
      <ellipse cx="48" cy="182" rx="50" ry="13" fill="#0f7a4b" />
      <ellipse cx="60" cy="170" rx="32" ry="9" fill="#168a57" />
      <path d="M606 262 L604 222 M604 234 L590 216 M604 232 L620 214" stroke="#6b4a2b" strokeWidth="4" strokeLinecap="round" />
      <ellipse cx="605" cy="211" rx="36" ry="10" fill="#0f7a4b" />
    </svg>
  );
}
