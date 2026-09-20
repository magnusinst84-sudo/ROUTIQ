import {
  Zap,
  ShieldCheck,
  Route,
  ArrowRight,
} from "lucide-react";

function formatMinutes(value) {
  if (
    value === null ||
    value === undefined ||
    Number.isNaN(Number(value))
  ) {
    return "--";
  }

  return `${Math.round(
    Number(value)
  )} min`;
}

function formatDistance(value) {
  if (
    value === null ||
    value === undefined ||
    Number.isNaN(Number(value))
  ) {
    return "--";
  }

  return `${Number(value).toFixed(1)} km`;
}

function RoutePreview({
  routeData,
}) {
  const hasRealRoute =
    routeData?.route_found;

  const fastest = hasRealRoute
    ? routeData.fastest_route
    : {
        eta_minutes: 28,
        distance_km: 8.4,
      };

  const safety = hasRealRoute
    ? routeData.safety_route
    : {
        eta_minutes: 34,
        distance_km: 9.1,
      };

  return (
    <section className="route-preview">
      <div className="route-preview-header">
        <div className="route-preview-heading">
          <Route size={16} />

          <strong>
            Route Preview
          </strong>

          <span className="demo-label">
            {hasRealRoute
              ? "Live Route"
              : "Demo Data"}
          </span>
        </div>
      </div>

      <div className="route-preview-body">
        <div className="route-preview-option fastest">
          <div className="route-option-title">
            <Zap size={17} />

            <span>
              Fastest Route
            </span>
          </div>

          <div className="route-time">
            {formatMinutes(
              fastest?.eta_minutes
            )}
          </div>

          <div className="route-distance">
            {formatDistance(
              fastest?.distance_km
            )}
          </div>

          <div className="route-progress fastest-progress">
            <span />
          </div>

          <p>
            Uses the lowest travel-time route.
          </p>
        </div>

        <div className="route-preview-divider" />

        <div className="route-preview-option safety">
          <div className="route-option-title">
            <ShieldCheck size={17} />

            <span>
              Safety-Weighted Route
            </span>
          </div>

          <div className="route-time">
            {formatMinutes(
              safety?.eta_minutes
            )}
          </div>

          <div className="route-distance">
            {formatDistance(
              safety?.distance_km
            )}
          </div>

          <div className="route-progress safety-progress">
            <span />
          </div>

          <p>
            Prioritises lower-risk areas.
          </p>
        </div>

        <div className="route-preview-divider" />

        <div className="route-preview-details">
          <div className="details-chart">
            <svg
              viewBox="0 0 40 32"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                d="M2 28V23H10V19H18V14H26V9H34V3H39"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>

          <p>
            Full risk comparison,
            safety routing and
            incident details coming soon.
          </p>

          <button
            type="button"
          >
            View details
            <ArrowRight size={10} />
          </button>
        </div>
      </div>
    </section>
  );
}

export default RoutePreview;