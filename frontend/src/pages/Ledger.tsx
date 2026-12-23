import { PdfButton } from "../homework";
import type { LedgerEntry } from "../types";
import { formatDate, money } from "../useApi";

// Every charge and payment of one learner, with the balance after each.
export default function Ledger({ entries }: { entries: LedgerEntry[] }) {
  if (entries.length === 0) return <p className="muted none">No fees charged yet.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>Date</th><th>Details</th><th className="number">Amount</th><th className="number">Balance</th><th><span className="hidden">Receipt</span></th></tr></thead>
        <tbody>
          {entries.map((e, i) => (
            <tr key={i}>
              <td>{formatDate(e.date)}</td>
              <td className="wrap">{e.text}</td>
              <td className={`number ${Number(e.amount) < 0 ? "text-green" : ""}`}>{money(e.amount)}</td>
              <td className="number">{money(e.balance)}</td>
              <td>{e.payment !== null && <PdfButton path={`/fees/payments/${e.payment}/pdf/`} label="Receipt" />}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function balanceWords(balance: string) {
  const value = Number(balance);
  return value > 0 ? "To pay" : value < 0 ? "Paid in advance" : "Nothing to pay";
}
