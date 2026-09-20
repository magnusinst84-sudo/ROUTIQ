import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api/v1";

export async function calculateRoute({
  origin,
  destination,
  alpha = 0.5,
  departAt = new Date().toISOString(),
}) {
  if (!origin || !destination) {
    throw new Error(
      "Origin and destination are required."
    );
  }

  const payload = {
    origin: {
      lat: Number(origin.lat),
      lng: Number(origin.lng),
    },

    destination: {
      lat: Number(destination.lat),
      lng: Number(destination.lng),
    },

    alpha: Number(alpha),

    depart_at: departAt,
  };

  console.log(
    "ROUTIQ route request:",
    payload
  );

  try {
    const response = await axios.post(
      `${API_BASE_URL}/route`,
      payload
    );

    console.log(
      "ROUTIQ route response:",
      response.data
    );

    return response.data;
  } catch (error) {
    console.error(
      "ROUTIQ route API error:",
      error
    );

    if (error.response) {
      const backendMessage =
        error.response.data?.detail ||
        error.response.data?.message ||
        error.response.data?.error;

      throw new Error(
        backendMessage ||
          `Route request failed with status ${error.response.status}.`
      );
    }

    if (error.request) {
      throw new Error(
        "Unable to reach the ROUTIQ backend. Please make sure the backend server is running."
      );
    }

    throw new Error(
      "Unable to create the route request."
    );
  }
}