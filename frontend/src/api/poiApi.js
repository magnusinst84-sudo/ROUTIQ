import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api/v1";

export async function searchPois(query) {
  if (!query || query.trim().length < 2) {
    return [];
  }

  try {
    const response = await axios.get(
      `${API_BASE_URL}/pois/search`,
      {
        params: {
          q: query.trim(),
        },
      }
    );

    return response.data || [];
  } catch (error) {
    console.error("POI search failed:", error);

    return [];
  }
}