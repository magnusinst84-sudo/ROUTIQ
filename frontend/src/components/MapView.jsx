import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  Polyline,
} from "react-leaflet";

import { useState } from "react";

import {
  Crosshair,
  Plus,
  Minus,
} from "lucide-react";

import { useMap } from "react-leaflet";

function MapControls({
  onLocationFound,
  onLocationError,
}) {
  const map = useMap();

  const handleLocation = () => {
    if (!navigator.geolocation) {
      onLocationError(
        "Location is not supported by this browser."
      );

      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const {
          latitude,
          longitude,
        } = position.coords;

        map.flyTo(
          [latitude, longitude],
          15,
          {
            duration: 1.2,
          }
        );

        onLocationFound({
          lat: latitude,
          lng: longitude,
        });
      },
      (error) => {
        console.error(
          "Location error:",
          error
        );

        if (
          error.code ===
          error.PERMISSION_DENIED
        ) {
          onLocationError(
            "Location permission was denied. Please allow location access."
          );
        } else if (
          error.code ===
          error.POSITION_UNAVAILABLE
        ) {
          onLocationError(
            "Your current location could not be determined."
          );
        } else if (
          error.code === error.TIMEOUT
        ) {
          onLocationError(
            "Location request timed out. Please try again."
          );
        } else {
          onLocationError(
            "Unable to get your current location."
          );
        }
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      }
    );
  };

  return (
    <div className="map-controls">
      <button
        type="button"
        data-tooltip="Zoom in"
        aria-label="Zoom in"
        onClick={() => map.zoomIn()}
      >
        <Plus
          size={19}
          strokeWidth={2.2}
        />
      </button>

      <button
        type="button"
        data-tooltip="Zoom out"
        aria-label="Zoom out"
        onClick={() => map.zoomOut()}
      >
        <Minus
          size={19}
          strokeWidth={2.2}
        />
      </button>

      <button
        type="button"
        data-tooltip="Use my location"
        aria-label="Use my location"
        onClick={handleLocation}
      >
        <Crosshair
          size={19}
          strokeWidth={2.2}
        />
      </button>
    </div>
  );
}

function convertGeoJsonCoordinates(
  coordinates
) {
  if (!Array.isArray(coordinates)) {
    return [];
  }

  return coordinates.map(
    ([lng, lat]) => [lat, lng]
  );
}

function MapView({
  origin,
  destination,
  routeData,
}) {
  const chennai = [
    13.0827,
    80.2707,
  ];

  const [userLocation, setUserLocation] =
    useState(null);

  const [locationError, setLocationError] =
    useState(null);

  const demoOrigin = [
    13.0108,
    80.2355,
  ];

  const demoDestination = [
    13.0500,
    80.2824,
  ];

  const demoFastestRoute = [
    demoOrigin,

    [13.0200, 80.2400],

    [13.0350, 80.2500],

    [13.0450, 80.2650],

    demoDestination,
  ];

  const demoSafetyRoute = [
    demoOrigin,

    [13.0180, 80.2450],

    [13.0300, 80.2550],

    [13.0420, 80.2700],

    demoDestination,
  ];

  const originPosition =
    origin &&
    Number.isFinite(
      Number(origin.lat)
    ) &&
    Number.isFinite(
      Number(origin.lng)
    )
      ? [
          Number(origin.lat),
          Number(origin.lng),
        ]
      : null;

  const destinationPosition =
    destination &&
    Number.isFinite(
      Number(destination.lat)
    ) &&
    Number.isFinite(
      Number(destination.lng)
    )
      ? [
          Number(destination.lat),
          Number(destination.lng),
        ]
      : null;

  const fastestCoordinates =
    routeData?.fastest_route
      ?.geometry?.coordinates;

  const safetyCoordinates =
    routeData?.safety_route
      ?.geometry?.coordinates;

  const fastestRoute =
    fastestCoordinates?.length
      ? convertGeoJsonCoordinates(
          fastestCoordinates
        )
      : originPosition &&
          destinationPosition
        ? [
            originPosition,
            destinationPosition,
          ]
        : demoFastestRoute;

  const safetyRoute =
    safetyCoordinates?.length
      ? convertGeoJsonCoordinates(
          safetyCoordinates
        )
      : originPosition &&
          destinationPosition
        ? [
            originPosition,
            destinationPosition,
          ]
        : demoSafetyRoute;

  const displayedOrigin =
    originPosition ||
    demoOrigin;

  const displayedDestination =
    destinationPosition ||
    demoDestination;

  return (
    <div className="map-container">
      <MapContainer
        center={chennai}
        zoom={12}
        scrollWheelZoom={true}
        zoomControl={false}
        className="real-map"
      >
        <TileLayer
          attribution="&copy; OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {fastestRoute.length > 1 && (
          <Polyline
            positions={fastestRoute}
            pathOptions={{
              color: "#4da3d9",
              weight: 6,
              opacity: 0.95,
            }}
          />
        )}

        {safetyRoute.length > 1 && (
          <Polyline
            positions={safetyRoute}
            pathOptions={{
              color: "#5fc7b5",
              weight: 5,
              opacity: 0.95,
              dashArray: "10 8",
            }}
          />
        )}

        <CircleMarker
          center={displayedOrigin}
          radius={9}
          pathOptions={{
            color: "#ffffff",
            weight: 3,
            fillColor: "#4da3d9",
            fillOpacity: 1,
          }}
        >
          <Popup>
            <strong>
              {origin?.name ||
                "Starting point"}
            </strong>

            <br />

            Origin
          </Popup>
        </CircleMarker>

        <CircleMarker
          center={displayedDestination}
          radius={9}
          pathOptions={{
            color: "#ffffff",
            weight: 3,
            fillColor: "#ec6a61",
            fillOpacity: 1,
          }}
        >
          <Popup>
            <strong>
              {destination?.name ||
                "Destination"}
            </strong>

            <br />

            Destination
          </Popup>
        </CircleMarker>

        {userLocation && (
          <CircleMarker
            center={[
              userLocation.lat,
              userLocation.lng,
            ]}
            radius={10}
            pathOptions={{
              color: "#ffffff",
              weight: 3,
              fillColor: "#3E7C74",
              fillOpacity: 1,
            }}
          >
            <Popup>
              <strong>
                Your location
              </strong>

              <br />

              Current position
            </Popup>
          </CircleMarker>
        )}

        <MapControls
          onLocationFound={(location) => {
            setUserLocation(location);
            setLocationError(null);
          }}
          onLocationError={(error) => {
            setLocationError(error);
          }}
        />
      </MapContainer>

      {locationError && (
        <div className="location-error">
          {locationError}
        </div>
      )}
    </div>
  );
}

export default MapView;