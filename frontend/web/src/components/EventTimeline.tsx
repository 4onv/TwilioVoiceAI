import { useState } from "react";
import { ListFilter, Logs } from "lucide-react";
import { STATE_LABELS, formatCallAlias, type TimelineEntry } from "@levi/shared/protocol";

export function EventTimeline({ entries, selectedId }: { entries: TimelineEntry[]; selectedId?: string }) {
  const [filtered, setFiltered] = useState(false);
  const rows = filtered && selectedId ? entries.filter(e => e.id === selectedId) : entries;
  return <section className="panel timeline">
    <div className="flex items-center justify-between">
      <h2><Logs />Event timeline <span className="count">{rows.length}</span></h2>
      <button aria-label="Filter to selected call" aria-pressed={filtered && !!selectedId}
        disabled={!selectedId} onClick={() => setFiltered(!filtered)}>
        <ListFilter size={15} />{filtered && selectedId ? "Selected call" : "All calls"}
      </button>
    </div>
    <div className="table-wrap" tabIndex={0} aria-label="Event history">
      <table>
        <thead><tr><th>Received (UTC)</th><th>Call ID</th><th>Scene</th><th>State</th></tr></thead>
        <tbody>{rows.slice().reverse().map((row, i) =>
          <tr key={row.id + row.receivedAt + i}>
            <td>{new Date(row.receivedAt).toISOString().slice(11, 19)}</td>
            <td>{formatCallAlias(row.id)}</td>
            <td>{row.scene.replace("_", " ")}</td>
            <td><span className="state" data-state={row.state}>{STATE_LABELS[row.state]}</span></td>
          </tr>)}</tbody>
      </table>
      {!rows.length && <p className="empty-history">Waiting for call events</p>}
    </div>
  </section>;
}
