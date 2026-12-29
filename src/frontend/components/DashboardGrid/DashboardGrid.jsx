import "./DashboardGrid.css";

export default function DashboardGrid({ statusBar, banner, widgets, overlay }) {
 const rows = Math.max(1, Math.ceil(widgets.length / 2));

 return (
  <div className="dashboard">
   <header className="dashboard__status">{statusBar}</header>
   <div className="dashboard__banner">{banner}</div>

   <main
    className="dashboard__grid"
    style={{ gridTemplateRows: `repeat(${rows}, 1fr)` }}
   >
    {widgets.length === 0 && (
     <p className="dashboard__empty">Niciun widget activ</p>
    )}
    {widgets.map((widget) => (
     <section
      key={widget.id}
      className="dashboard__slot"
      aria-label={widget.title}
     >
      {widget.element}
     </section>
    ))}
   </main>

   {overlay}
  </div>
 );
}
