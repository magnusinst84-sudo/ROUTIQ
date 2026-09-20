import {
  MapPin,
  Navigation,
  ArrowUpDown,
  Search,
} from "lucide-react";

import { useEffect, useState } from "react";

import { searchPois } from "../api/poiApi";
import { calculateRoute } from "../api/routeApi";

function SearchPanel({
  origin,
  destination,
  setOrigin,
  setDestination,
  routeLoading,
  setRouteData,
  setRouteLoading,
  setRouteError,
}) {
  const [originText, setOriginText] =
    useState("");

  const [destinationText, setDestinationText] =
    useState("");

  const [originResults, setOriginResults] =
    useState([]);

  const [
    destinationResults,
    setDestinationResults,
  ] = useState([]);

  const [activeSearch, setActiveSearch] =
    useState(null);

  useEffect(() => {
    if (originText.trim().length < 2) {
      setOriginResults([]);
      return;
    }

    const timer = setTimeout(async () => {
      const results =
        await searchPois(originText);

      setOriginResults(results);
    }, 300);

    return () => clearTimeout(timer);
  }, [originText]);

  useEffect(() => {
    if (
      destinationText.trim().length < 2
    ) {
      setDestinationResults([]);
      return;
    }

    const timer = setTimeout(async () => {
      const results =
        await searchPois(destinationText);

      setDestinationResults(results);
    }, 300);

    return () => clearTimeout(timer);
  }, [destinationText]);

  const handleOriginSelect = (poi) => {
    setOrigin(poi);
    setOriginText(poi.name);
    setOriginResults([]);
    setActiveSearch("origin");
    setRouteData(null);
    setRouteError(null);
  };

  const handleDestinationSelect = (poi) => {
    setDestination(poi);
    setDestinationText(poi.name);
    setDestinationResults([]);
    setActiveSearch("destination");
    setRouteData(null);
    setRouteError(null);
  };

  const handleSwap = () => {
    const oldOrigin = origin;
    const oldDestination = destination;

    const oldOriginText = originText;
    const oldDestinationText =
      destinationText;

    setOrigin(oldDestination);
    setDestination(oldOrigin);

    setOriginText(oldDestinationText);
    setDestinationText(oldOriginText);

    setActiveSearch("origin");

    setRouteData(null);
    setRouteError(null);
  };

  const handlePopularPlace = async (
    placeName
  ) => {
    const target =
      activeSearch === "destination"
        ? "destination"
        : "origin";

    setActiveSearch(target);

    try {
      const results =
        await searchPois(placeName);

      if (results.length === 0) {
        if (target === "origin") {
          setOriginText(placeName);
          setOrigin(null);
        } else {
          setDestinationText(placeName);
          setDestination(null);
        }

        return;
      }

      const poi = results[0];

      if (target === "origin") {
        setOrigin(poi);
        setOriginText(poi.name);
        setOriginResults([]);
      } else {
        setDestination(poi);
        setDestinationText(poi.name);
        setDestinationResults([]);
      }

      setRouteData(null);
      setRouteError(null);
    } catch (error) {
      console.error(
        "Popular place search failed:",
        error
      );

      setRouteError(
        "Unable to find that popular place."
      );
    }
  };

  const handleFindRoute = async () => {
    if (!origin || !destination) {
      setRouteError(
        "Please select both a starting point and destination."
      );

      return;
    }

    if (
      Number(origin.lat) ===
        Number(destination.lat) &&
      Number(origin.lng) ===
        Number(destination.lng)
    ) {
      setRouteError(
        "Starting point and destination cannot be the same."
      );

      return;
    }

    setRouteLoading(true);
    setRouteError(null);
    setRouteData(null);

    try {
      const data = await calculateRoute({
        origin,
        destination,
        alpha: 0.5,
        departAt:
          new Date().toISOString(),
      });

      if (!data.route_found) {
        setRouteError(
          data.reason ||
            "No route could be found between these locations."
        );

        setRouteData(null);

        return;
      }

      setRouteData(data);
    } catch (error) {
      console.error(
        "Find Route failed:",
        error
      );

      setRouteData(null);

      setRouteError(
        error.message ||
          "Unable to calculate the route."
      );
    } finally {
      setRouteLoading(false);
    }
  };

  return (
    <section className="search-panel">
      <div className="search-eyebrow">
        PLAN YOUR JOURNEY
      </div>

      <h1>Find a safer route</h1>

      <div className="search-input-wrapper">
        <div className="search-icon origin-icon">
          <MapPin size={18} />
        </div>

        <input
          type="text"
          value={originText}
          placeholder="Starting point"
          onChange={(event) => {
            setOriginText(
              event.target.value
            );

            setOrigin(null);
            setActiveSearch("origin");
            setRouteData(null);
            setRouteError(null);
          }}
          onFocus={() => {
            setActiveSearch("origin");
          }}
        />

        {activeSearch === "origin" &&
          originResults.length > 0 && (
            <div className="poi-results">
              {originResults.map(
                (poi, index) => (
                  <button
                    key={`${poi.name}-${poi.lat}-${poi.lng}-${index}`}
                    className="poi-result"
                    type="button"
                    onMouseDown={(event) => {
                      event.preventDefault();

                      handleOriginSelect(
                        poi
                      );
                    }}
                  >
                    <Search size={15} />

                    <div className="poi-result-text">
                      <strong>
                        {poi.name}
                      </strong>

                      {poi.address && (
                        <span>
                          {poi.address}
                        </span>
                      )}
                    </div>
                  </button>
                )
              )}
            </div>
          )}
      </div>

      <button
        className="swap-button"
        onClick={handleSwap}
        type="button"
        title="Swap origin and destination"
        aria-label="Swap origin and destination"
      >
        <ArrowUpDown size={19} />
      </button>

      <div className="search-input-wrapper">
        <div className="search-icon destination-icon">
          <Navigation size={18} />
        </div>

        <input
          type="text"
          value={destinationText}
          placeholder="Destination"
          onChange={(event) => {
            setDestinationText(
              event.target.value
            );

            setDestination(null);
            setActiveSearch(
              "destination"
            );

            setRouteData(null);
            setRouteError(null);
          }}
          onFocus={() => {
            setActiveSearch(
              "destination"
            );
          }}
        />

        {activeSearch === "destination" &&
          destinationResults.length > 0 && (
            <div className="poi-results">
              {destinationResults.map(
                (poi, index) => (
                  <button
                    key={`${poi.name}-${poi.lat}-${poi.lng}-${index}`}
                    className="poi-result"
                    type="button"
                    onMouseDown={(event) => {
                      event.preventDefault();

                      handleDestinationSelect(
                        poi
                      );
                    }}
                  >
                    <Search size={15} />

                    <div className="poi-result-text">
                      <strong>
                        {poi.name}
                      </strong>

                      {poi.address && (
                        <span>
                          {poi.address}
                        </span>
                      )}
                    </div>
                  </button>
                )
              )}
            </div>
          )}
      </div>

      <button
        className={`find-route-button ${
          origin && destination
            ? "active"
            : ""
        }`}
        disabled={
          !origin ||
          !destination ||
          routeLoading
        }
        onClick={handleFindRoute}
        type="button"
      >
        <Navigation size={17} />

        {routeLoading
          ? "Finding route..."
          : "Find Route"}
      </button>

      <div className="popular-places">
        <div className="popular-title">
          POPULAR PLACES
        </div>

        <div className="popular-buttons">
          <button
            type="button"
            onMouseDown={(event) => {
              event.preventDefault();

              handlePopularPlace(
                "VIT Chennai"
              );
            }}
          >
            VIT Chennai
          </button>

          <button
            type="button"
            onMouseDown={(event) => {
              event.preventDefault();

              handlePopularPlace(
                "Anna University"
              );
            }}
          >
            Anna University
          </button>

          <button
            type="button"
            onMouseDown={(event) => {
              event.preventDefault();

              handlePopularPlace(
                "Marina Beach"
              );
            }}
          >
            Marina Beach
          </button>
        </div>
      </div>
    </section>
  );
}

export default SearchPanel;