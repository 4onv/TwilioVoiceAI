import { Headphones, Phone, PhoneOff } from "lucide-react";
import { formatCallAlias, STATE_LABELS, type CallRecord } from "@levi/shared/protocol";

interface Props {
  active: CallRecord[];
  recent: CallRecord[];
  selectedId?: string;
  onSelect: (id?: string) => void;
}

export function CallList({ active, recent, selectedId, onSelect }: Props) {
  function group(title: string, records: CallRecord[], ended: boolean) {
    const Icon = ended ? PhoneOff : Phone;
    return <section className="call-group">
      <h3 className="micro">{title}<span>{records.length}</span></h3>
      {records.length === 0 && <div className="empty-calls">
        <Icon size={21} />{ended ? "No recent calls" : "No active calls"}
      </div>}
      {records.map(call => <button key={call.id} aria-pressed={selectedId === call.id}
        onClick={() => onSelect(selectedId === call.id ? undefined : call.id)}>
        <Icon size={16} />
        <span>{formatCallAlias(call.id)}<small>{STATE_LABELS[call.state]}</small></span>
      </button>)}
    </section>;
  }

  return <section className="panel calls">
    <h2><Headphones />Calls</h2>
    <div className="groups">{group("Active", active, false)}{group("Recent", recent, true)}</div>
  </section>;
}
