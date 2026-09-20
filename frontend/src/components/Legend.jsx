function Legend() {
  return (
    <section className="legend">
      <div className="legend-title">
        Risk Level{" "}
        <span>(Demo Data)</span>
      </div>

      <div className="legend-item">
        <span className="legend-box low" />
        Lower risk area
      </div>

      <div className="legend-item">
        <span className="legend-box high" />
        Higher risk area
      </div>

      <div className="legend-item">
        <span className="legend-box hatched" />
        Lower confidence
      </div>

      <div className="legend-item">
        <span className="legend-box insufficient" />
        Insufficient data
      </div>

      <div className="legend-divider" />

      <div className="legend-item">
        <span className="legend-route fastest" />
        Fastest route
      </div>

      <div className="legend-item">
        <span className="legend-route safety" />
        Safety-weighted
      </div>
    </section>
  );
}

export default Legend;