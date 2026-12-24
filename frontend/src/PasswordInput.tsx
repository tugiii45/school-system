import { useId, useState } from "react";

type Props = {
  label: string;
  autoComplete: "current-password" | "new-password";
  value: string;
  onChange: (value: string) => void;
};

// A password box with a Show button.
export default function PasswordInput({ label, autoComplete, value, onChange }: Props) {
  const id = useId();
  const [showing, setShowing] = useState(false);
  return (
    <div className="password">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type={showing ? "text" : "password"}
        autoComplete={autoComplete}
        autoCapitalize="none"
        spellCheck={false}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        required
      />
      <button type="button" className="link" aria-pressed={showing} onClick={() => setShowing(!showing)}>
        {showing ? "Hide" : "Show"}<span className="hidden"> {label.toLowerCase()}</span>
      </button>
    </div>
  );
}
