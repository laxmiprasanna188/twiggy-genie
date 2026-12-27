
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

async function apiRequest<T>(
  endpoint: string,
  token: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      ...options.headers,
    },
    cache: "no-store",
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);

    throw new Error(
      errorData?.detail || `API request failed: ${response.status}`
    );
  }

  return response.json();
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  is_open: boolean;
  rating: number;
  prep_time_min: number | null;
  price_band: number;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  is_veg: boolean;
  is_jain: boolean;
  has_egg: boolean;
  price_inr: number;
  spice_level: string;
  allergens_json: string[] | string;
  prep_minutes: number;
  rating: number;
}

export interface CartItem {
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  price_inr: number;
  quantity: number;
  subtotal: number;
}

export interface CartResponse {
  items: CartItem[];
  total_items: number;
  total_inr: number;
}

export interface ChatResponse {
  reply: string;
  model: string;
}

export interface CartAcknowledgementResponse {
  success: boolean;
  acknowledged: boolean;
  total_inr: number;
  message: string;
}

export async function acknowledgeCart(
  token: string,
  acknowledged: boolean
): Promise<CartAcknowledgementResponse> {
  return apiRequest<CartAcknowledgementResponse>(
    "/api/cart/acknowledge",
    token,
    {
      method: "POST",
      body: JSON.stringify({ acknowledged }),
    }
  );
}

export async function fetchRestaurants(token: string) {
  return apiRequest<{
    city: string;
    restaurants: Restaurant[];
  }>("/api/restaurants", token);
}

export async function fetchRestaurantMenu(
  token: string,
  restaurantId: string
) {
  return apiRequest<{
    restaurant_id: string;
    dishes: Dish[];
  }>(
    `/api/restaurants/${encodeURIComponent(restaurantId)}/dishes`,
    token
  );
}

export async function addCartItem(
  token: string,
  restaurantId: string,
  dishId: string,
  quantity = 1
) {
  return apiRequest<{
    message: string;
    dish_id: string;
  }>("/api/cart/items", token, {
    method: "POST",
    body: JSON.stringify({
      restaurant_id: restaurantId,
      dish_id: dishId,
      quantity,
    }),
  });
}

export async function fetchCart(token: string) {
  return apiRequest<CartResponse>("/api/cart", token);
}

export async function updateCartItem(
  token: string,
  dishId: string,
  quantity: number
) {
  return apiRequest<{ message: string }>(
    `/api/cart/items/${encodeURIComponent(dishId)}`,
    token,
    {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }
  );
}

export async function removeCartItem(
  token: string,
  dishId: string
) {
  return apiRequest<{ message: string }>(
    `/api/cart/items/${encodeURIComponent(dishId)}`,
    token,
    {
      method: "DELETE",
    }
  );
}

export async function sendChatMessage(
  token: string,
  message: string
) {
  return apiRequest<ChatResponse>("/api/chat", token, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}
