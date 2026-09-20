import { useState } from "react";

import Header from "./components/Header";
import SearchPanel from "./components/SearchPanel";
import MapView from "./components/MapView";
import Legend from "./components/Legend";
import RoutePreview from "./components/RoutePreview";

function App() {
  const [origin, setOrigin] = useState(null);
  const [destination, setDestination] = useState(null);

  const [routeData, setRouteData] = useState(null);

  const [riskData, setRiskData] = useState([]);

  const [routeLoading, setRouteLoading] = useState(false);

  const [routeError, setRouteError] = useState(null);

  return (
    <div className="app">
      <Header />

      <main className="main-content">
        <SearchPanel
          origin={origin}
          destination={destination}
          setOrigin={setOrigin}
          setDestination={setDestination}
          routeLoading={routeLoading}
          setRouteData={setRouteData}
          setRouteLoading={setRouteLoading}
          setRouteError={setRouteError}
        />

        <MapView
          origin={origin}
          destination={destination}
          routeData={routeData}
          riskData={riskData}
        />

        <Legend />

        <RoutePreview
          routeData={routeData}
          origin={origin}
          destination={destination}
        />

        {routeError && (
          <div className="route-error">
            {routeError}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;