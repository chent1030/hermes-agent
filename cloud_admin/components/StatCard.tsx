export function StatCard({
  label,
  value,
  note,
}: {
  label: string;
  value: string | number;
  note: string;
}) {
  return (
    <section className="card">
      <div className="muted">{label}</div>
      <div className="metric">{value}</div>
      <div className="muted">{note}</div>
    </section>
  );
}
