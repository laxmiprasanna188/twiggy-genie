
"use client";

import { useEffect, useMemo, useState } from "react";
import {
  acknowledgeCart,
  fetchRestaurants,
  fetchRestaurantMenu,
  addCartItem,
  fetchCart,
  updateCartItem,
  removeCartItem,
  sendChatMessage,
  type Restaurant,
  type Dish,
  type CartResponse,
  type CartItem,
} from "@/lib/api";

const categories = [
  { name: "All", icon: "🍽️" },
  { name: "Biryani", icon: "🍛" },
  { name: "Pizza", icon: "🍕" },
  { name: "Burgers", icon: "🍔" },
  { name: "South Indian", icon: "🥞" },
  { name: "Desserts", icon: "🍰" },
];

const emptyCart: CartResponse = {
  items: [],
  total_items: 0,
  total_inr: 0,
};

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export default function Home() {
  const [search, setSearch] = useState("");
  const [activeCategory, setActiveCategory] = useState("All");
  const [diet, setDiet] = useState("veg");

  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [authToken, setAuthToken] = useState("");

  const [selectedRestaurant, setSelectedRestaurant] =
    useState<Restaurant | null>(null);
  const [menu, setMenu] = useState<Dish[]>([]);
  const [menuLoading, setMenuLoading] = useState(false);
  const [menuError, setMenuError] = useState("");

  const [cart, setCart] = useState<CartResponse>(emptyCart);
  const [cartOpen, setCartOpen] = useState(false);
  const [cartLoading, setCartLoading] = useState(false);
  const [cartError, setCartError] = useState("");
  const [addingDish, setAddingDish] = useState("");

  // High-value acknowledgement
  const [highValueAcknowledged, setHighValueAcknowledged] =
    useState(false);
  const [acknowledgementError, setAcknowledgementError] =
    useState("");
  const [acknowledgementMessage, setAcknowledgementMessage] =
    useState("");

  const requiresHighValueAck = Number(cart.total_inr) > 2000;

  // Genie chat state
  const [chatOpen, setChatOpen] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [chatError, setChatError] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "Hi! I'm Twiggy Genie 🧞 Tell me what you're craving. I can help you discover restaurants and dishes based on your preferences.",
    },
  ]);

  // Development authentication and restaurant loading
  useEffect(() => {
    let cancelled = false;

    async function loadRestaurants() {
      try {
        setLoading(true);
        setError("");
        setAuthToken("");
        setCart(emptyCart);
        setHighValueAcknowledged(false);
        setAcknowledgementError("");
        setAcknowledgementMessage("");

        const response = await fetch(
          `${(process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "")}/api/eval/token`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
            },
            body: JSON.stringify({
              city: "Hyderabad",
              diet,
              allergens: [],
              budget: 2000,
            }),
          }
        );

        if (!response.ok) {
          throw new Error("Unable to generate test token");
        }

        const tokenData = await response.json();

        if (cancelled) return;

        setAuthToken(tokenData.token);

        const data = await fetchRestaurants(tokenData.token);

        if (cancelled) return;

        setRestaurants(data.restaurants || []);

        const cartData = await fetchCart(tokenData.token);

        if (!cancelled) {
          setCart(cartData);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load restaurants"
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadRestaurants();

    return () => {
      cancelled = true;
    };
  }, [diet]);

  // Refresh cart
  async function refreshCart() {
    if (!authToken) return;

    try {
      setCartLoading(true);
      setCartError("");

      const data = await fetchCart(authToken);

      setCart(data);
      setHighValueAcknowledged(false);
      setAcknowledgementError("");
      setAcknowledgementMessage("");
    } catch (err) {
      setCartError(
        err instanceof Error ? err.message : "Unable to load cart"
      );
    } finally {
      setCartLoading(false);
    }
  }

  // Backend-connected high-value acknowledgement
  async function handleAcknowledgement(checked: boolean) {
    setAcknowledgementError("");
    setAcknowledgementMessage("");

    if (!checked) {
      setHighValueAcknowledged(false);
      return;
    }

    if (!authToken) {
      setAcknowledgementError("Authentication is unavailable.");
      return;
    }

    try {
      const response = await acknowledgeCart(authToken, true);

      setHighValueAcknowledged(true);
      setAcknowledgementMessage(response.message);
    } catch (err) {
      setHighValueAcknowledged(false);
      setAcknowledgementError(
        err instanceof Error
          ? err.message
          : "Acknowledgement failed."
      );
    }
  }

  // Open restaurant menu
  async function openRestaurantMenu(restaurant: Restaurant) {
    if (!authToken || !restaurant.is_open) return;

    setSelectedRestaurant(restaurant);
    setMenu([]);
    setMenuError("");

    try {
      setMenuLoading(true);

      const data = await fetchRestaurantMenu(
        authToken,
        restaurant.id
      );

      setMenu(data.dishes || []);
    } catch (err) {
      setMenuError(
        err instanceof Error ? err.message : "Unable to load menu"
      );
    } finally {
      setMenuLoading(false);
    }
  }

  function closeMenu() {
    setSelectedRestaurant(null);
    setMenu([]);
    setMenuError("");
  }

  // Add dish to cart
  async function handleAddToCart(dish: Dish) {
    if (!authToken || !selectedRestaurant) return;

    try {
      setAddingDish(dish.id);

      await addCartItem(
        authToken,
        selectedRestaurant.id,
        dish.id,
        1
      );

      await refreshCart();
    } catch (err) {
      alert(
        err instanceof Error ? err.message : "Unable to add dish"
      );
    } finally {
      setAddingDish("");
    }
  }

  // Update quantity
  async function changeQuantity(item: CartItem, quantity: number) {
    if (!authToken) return;

    try {
      setCartError("");

      if (quantity <= 0) {
        await removeCartItem(authToken, item.dish_id);
      } else {
        await updateCartItem(
          authToken,
          item.dish_id,
          quantity
        );
      }

      await refreshCart();
    } catch (err) {
      setCartError(
        err instanceof Error
          ? err.message
          : "Unable to update cart"
      );
    }
  }

  // Remove item
  async function handleRemove(item: CartItem) {
    if (!authToken) return;

    try {
      setCartError("");

      await removeCartItem(authToken, item.dish_id);

      await refreshCart();
    } catch (err) {
      setCartError(
        err instanceof Error
          ? err.message
          : "Unable to remove item"
      );
    }
  }

  // Send message to AI backend
  async function handleSendMessage(message?: string) {
    const text = (message ?? chatInput).trim();

    if (!text || !authToken || chatLoading) return;

    setChatInput("");
    setChatError("");

    setMessages((previous) => [
      ...previous,
      { role: "user", content: text },
    ]);

    setChatLoading(true);

    try {
      const response = await sendChatMessage(authToken, text);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: response.reply,
        },
      ]);

      await refreshCart();
    } catch (err) {
      setChatError(
        err instanceof Error
          ? err.message
          : "Genie could not respond. Please try again."
      );
    } finally {
      setChatLoading(false);
    }
  }

  // Restaurant search and category filtering
  const filteredRestaurants = useMemo(() => {
    return restaurants.filter((restaurant) => {
      const matchesCategory =
        activeCategory === "All" ||
        restaurant.cuisine
          ?.toLowerCase()
          .includes(activeCategory.toLowerCase());

      const matchesSearch =
        restaurant.name.toLowerCase().includes(search.toLowerCase()) ||
        restaurant.cuisine.toLowerCase().includes(search.toLowerCase());

      return matchesCategory && matchesSearch;
    });
  }, [restaurants, search, activeCategory]);

  return (
    <main className="min-h-screen bg-[#fffaf5] text-[#29231f]">
      {/* Header */}
      <header className="sticky top-0 z-20 border-b border-orange-100 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <a
            href="#home"
            className="text-2xl font-extrabold text-orange-600"
          >
            🍊 Twiggy Genie
          </a>

          <nav className="hidden items-center gap-8 text-sm font-medium text-gray-600 md:flex">
            <a href="#home" className="hover:text-orange-600">
              Home
            </a>
            <a href="#restaurants" className="hover:text-orange-600">
              Restaurants
            </a>
            <a href="#genie" className="hover:text-orange-600">
              AI Assistant
            </a>
          </nav>

          <button
            onClick={() => {
              setCartOpen(true);
              refreshCart();
            }}
            className="rounded-full bg-orange-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-orange-600"
          >
            🛒 Cart ({cart.total_items})
          </button>
        </div>
      </header>

      {/* Hero */}
      <section
        id="home"
        className="mx-auto max-w-7xl px-5 py-14 md:py-20"
      >
        <div className="grid items-center gap-10 md:grid-cols-2">
          <div>
            <span className="inline-block rounded-full bg-orange-100 px-4 py-2 text-sm font-semibold text-orange-700">
              ✨ Your smart food companion
            </span>

            <h1 className="mt-6 text-4xl font-extrabold md:text-6xl">
              Cravings meet
              <span className="block text-orange-500">
                their Genie!
              </span>
            </h1>

            <p className="mt-5 max-w-lg text-lg leading-8 text-gray-600">
              Discover delicious food, explore restaurants and let Twiggy
              Genie help you find something you'll love.
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <a
                href="#restaurants"
                className="rounded-full bg-orange-500 px-7 py-3.5 text-center font-bold text-white"
              >
                Explore food →
              </a>

              <button
                onClick={() => setChatOpen(true)}
                className="rounded-full border border-orange-200 bg-white px-7 py-3.5 font-bold text-orange-600"
              >
                Ask the Genie ✨
              </button>
            </div>

            <div className="mt-9 flex gap-8 text-sm text-gray-500">
              <div>
                <p className="text-2xl font-extrabold text-gray-900">
                  120+
                </p>
                <p>Restaurants</p>
              </div>
              <div>
                <p className="text-2xl font-extrabold text-gray-900">
                  3000+
                </p>
                <p>Dishes</p>
              </div>
              <div>
                <p className="text-2xl font-extrabold text-gray-900">
                  AI
                </p>
                <p>Food assistant</p>
              </div>
            </div>
          </div>

          <div className="flex min-h-80 items-center justify-center rounded-[2rem] bg-gradient-to-br from-orange-200 via-orange-100 to-yellow-100 p-8">
            <div className="text-center">
              <div className="text-9xl">🍱</div>
              <div className="mt-5 inline-block rounded-2xl bg-white px-6 py-4 shadow-lg">
                <p className="font-bold">What's your craving?</p>
                <p className="mt-1 text-sm text-gray-500">
                  Your next favourite meal is waiting!
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Search and Preferences */}
      <section className="mx-auto max-w-7xl px-5 py-10">
        <div className="rounded-3xl border border-orange-100 bg-white p-6 shadow-sm md:p-9">
          <p className="text-sm font-bold uppercase tracking-wider text-orange-500">
            Find your favourites
          </p>

          <h2 className="mt-2 text-2xl font-extrabold">
            What would you like to eat?
          </h2>

          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search restaurants or cuisines..."
              className="min-w-0 flex-1 rounded-xl border border-gray-200 bg-gray-50 px-5 py-4 outline-none focus:border-orange-400"
            />

            <button
              onClick={() => setSearch("")}
              className="rounded-xl bg-orange-500 px-7 py-4 font-bold text-white"
            >
              Clear search
            </button>
          </div>

          <div className="mt-6">
            <label
              htmlFor="diet"
              className="mb-2 block font-bold"
            >
              Your dietary preference
            </label>

            <select
              id="diet"
              value={diet}
              onChange={(e) => setDiet(e.target.value)}
              className="w-full rounded-xl border border-orange-200 bg-white px-4 py-3 sm:max-w-sm"
            >
              <option value="veg">Vegetarian</option>
              <option value="jain">Jain</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="nonveg">Non-Vegetarian</option>
            </select>

            <p className="mt-2 text-sm text-gray-500">
              Menus are filtered according to your selected preference.
            </p>

            {loading && (
              <p className="mt-2 text-sm text-orange-600">
                Updating preferences...
              </p>
            )}
          </div>
        </div>
      </section>

      {/* Restaurants */}
      <section
        id="restaurants"
        className="mx-auto max-w-7xl px-5 py-12"
      >
        <p className="font-semibold text-orange-500">
          Explore by category
        </p>

        <h2 className="mt-2 text-3xl font-extrabold">
          Popular choices
        </h2>

        <div className="mt-7 flex flex-wrap gap-3">
          {categories.map((category) => (
            <button
              key={category.name}
              onClick={() => setActiveCategory(category.name)}
              className={`rounded-full border px-5 py-3 font-semibold ${
                activeCategory === category.name
                  ? "border-orange-500 bg-orange-500 text-white"
                  : "border-orange-100 bg-white text-gray-700"
              }`}
            >
              {category.icon} {category.name}
            </button>
          ))}
        </div>

        <div className="mt-10 flex items-end justify-between">
          <div>
            <p className="text-sm font-semibold text-orange-500">
              Handpicked for you
            </p>
            <h2 className="mt-1 text-3xl font-extrabold">
              Restaurants to explore
            </h2>
          </div>

          <span className="text-sm text-gray-500">
            {loading
              ? "Loading..."
              : `${filteredRestaurants.length} results`}
          </span>
        </div>

        {loading ? (
          <div className="mt-8 rounded-2xl bg-white p-10 text-center">
            Loading restaurants...
          </div>
        ) : error ? (
          <div className="mt-8 rounded-2xl bg-white p-10 text-center text-red-600">
            {error}
          </div>
        ) : filteredRestaurants.length === 0 ? (
          <div className="mt-8 rounded-2xl bg-white p-10 text-center">
            <p className="text-4xl">🔎</p>
            <h3 className="mt-4 text-xl font-bold">
              No restaurants found
            </h3>
            <p className="mt-2 text-gray-500">
              Try another search or category.
            </p>
          </div>
        ) : (
          <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {filteredRestaurants.map((restaurant) => (
              <article
                key={restaurant.id}
                className="overflow-hidden rounded-3xl border border-orange-100 bg-white shadow-sm"
              >
                <div className="flex h-44 items-center justify-center bg-gradient-to-br from-orange-100 to-yellow-100">
                  <span className="text-8xl">🍽️</span>
                </div>

                <div className="p-5">
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-xl font-extrabold">
                      {restaurant.name}
                    </h3>

                    <span className="shrink-0 rounded-lg bg-green-100 px-2.5 py-1 text-sm font-bold text-green-700">
                      ★ {restaurant.rating}
                    </span>
                  </div>

                  <p className="mt-2 text-sm text-gray-500">
                    {restaurant.cuisine}
                  </p>

                  <div className="mt-5 flex items-center justify-between border-t border-gray-100 pt-4 text-sm">
                    <span>
                      🕒{" "}
                      {restaurant.prep_time_min
                        ? `${restaurant.prep_time_min} min`
                        : "Time unavailable"}
                    </span>

                    <span
                      className={
                        restaurant.is_open
                          ? "font-semibold text-green-600"
                          : "font-semibold text-red-500"
                      }
                    >
                      {restaurant.is_open ? "Open" : "Closed"}
                    </span>
                  </div>

                  <button
                    onClick={() => openRestaurantMenu(restaurant)}
                    disabled={
                      !authToken || loading || !restaurant.is_open
                    }
                    className="mt-5 w-full rounded-xl bg-orange-500 py-3 font-bold text-white hover:bg-orange-600 disabled:opacity-50"
                  >
                    View Menu →
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Menu Modal */}
      {selectedRestaurant && (
        <div
          className="fixed inset-0 z-40 flex items-center justify-center bg-black/50 p-4"
          onClick={closeMenu}
        >
          <div
            className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-[#fffaf5] p-6 shadow-2xl md:p-8"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between">
              <div>
                <p className="text-sm font-semibold text-orange-500">
                  Restaurant menu
                </p>

                <h2 className="mt-1 text-2xl font-extrabold">
                  {selectedRestaurant.name}
                </h2>

                <p className="mt-1 text-sm text-gray-500">
                  {selectedRestaurant.cuisine}
                </p>

                <p className="mt-2 text-xs font-semibold text-orange-600">
                  Preference: {diet}
                </p>
              </div>

              <button
                onClick={closeMenu}
                className="rounded-full bg-orange-100 px-4 py-2 font-bold text-orange-700"
              >
                ✕
              </button>
            </div>

            <div className="my-6 border-t border-orange-100" />

            {menuLoading ? (
              <p className="py-12 text-center">Loading menu...</p>
            ) : menuError ? (
              <p className="rounded-xl bg-white p-6 text-center text-red-600">
                {menuError}
              </p>
            ) : menu.length === 0 ? (
              <p className="py-10 text-center">
                No compatible dishes available.
              </p>
            ) : (
              <div className="space-y-4">
                <p className="font-bold text-gray-700">
                  Available dishes ({menu.length})
                </p>

                {menu.map((dish) => (
                  <div
                    key={dish.id}
                    className="rounded-2xl border border-orange-100 bg-white p-5"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="font-bold">{dish.name}</h3>

                          <span
                            className={`rounded px-2 py-1 text-xs font-semibold ${
                              dish.is_veg
                                ? "bg-green-100 text-green-700"
                                : "bg-red-100 text-red-700"
                            }`}
                          >
                            {dish.is_veg ? "VEG" : "NON-VEG"}
                          </span>

                          {diet === "jain" && dish.is_jain && (
                            <span className="rounded bg-emerald-100 px-2 py-1 text-xs font-semibold text-emerald-700">
                              JAIN
                            </span>
                          )}
                        </div>

                        <p className="mt-2 text-sm text-gray-500">
                          {dish.is_jain ? "Jain available" : ""}
                          {dish.is_jain && dish.has_egg ? " • " : ""}
                          {dish.has_egg ? "Contains egg" : ""}
                          {!dish.is_jain && !dish.has_egg
                            ? "Freshly prepared"
                            : ""}
                        </p>
                      </div>

                      <p className="shrink-0 font-extrabold text-orange-600">
                        ₹{dish.price_inr}
                      </p>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                      <div className="flex gap-3 text-xs text-gray-500">
                        {dish.rating != null && (
                          <span>★ {dish.rating}</span>
                        )}
                        {dish.prep_minutes != null && (
                          <span>🕒 {dish.prep_minutes} min</span>
                        )}
                        {dish.spice_level != null && (
                          <span>🌶️ Spice: {dish.spice_level}</span>
                        )}
                      </div>

                      <button
                        onClick={() => handleAddToCart(dish)}
                        disabled={addingDish === dish.id}
                        className="rounded-xl bg-orange-500 px-5 py-2 font-bold text-white hover:bg-orange-600 disabled:opacity-50"
                      >
                        {addingDish === dish.id
                          ? "Adding..."
                          : "＋ Add to cart"}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <button
              onClick={closeMenu}
              className="mt-7 w-full rounded-xl border border-orange-200 bg-white py-3 font-bold text-orange-600"
            >
              Back to restaurants
            </button>
          </div>
        </div>
      )}

      {/* Cart Modal */}
      {cartOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={() => setCartOpen(false)}
        >
          <div
            className="max-h-[85vh] w-full max-w-xl overflow-y-auto rounded-3xl bg-[#fffaf5] p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 className="text-2xl font-extrabold">
                🛒 Your Cart
              </h2>

              <button
                onClick={() => setCartOpen(false)}
                className="rounded-full bg-orange-100 px-4 py-2 font-bold text-orange-700"
              >
                ✕
              </button>
            </div>

            <div className="my-5 border-t border-orange-100" />

            {cartLoading ? (
              <p className="py-10 text-center">Loading cart...</p>
            ) : cartError ? (
              <p className="py-5 text-center text-red-600">
                {cartError}
              </p>
            ) : cart.items.length === 0 ? (
              <div className="py-10 text-center">
                <p className="text-5xl">🛍️</p>
                <p className="mt-4 font-bold">Your cart is empty</p>
                <p className="mt-2 text-sm text-gray-500">
                  Explore restaurants and add some dishes.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {cart.items.map((item) => (
                  <div
                    key={item.dish_id}
                    className="rounded-2xl border border-orange-100 bg-white p-4"
                  >
                    <div className="flex justify-between gap-3">
                      <div>
                        <h3 className="font-bold">
                          {item.dish_name}
                        </h3>

                        <p className="mt-1 text-xs text-gray-500">
                          {item.restaurant_name}
                        </p>

                        <p className="mt-2 font-semibold text-orange-600">
                          ₹{item.price_inr} each
                        </p>
                      </div>

                      <p className="font-extrabold">
                        ₹{item.subtotal}
                      </p>
                    </div>

                    <div className="mt-4 flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <button
                          onClick={() =>
                            changeQuantity(item, item.quantity - 1)
                          }
                          className="h-9 w-9 rounded-full bg-orange-100 font-bold text-orange-700"
                        >
                          −
                        </button>

                        <span className="font-bold">
                          {item.quantity}
                        </span>

                        <button
                          onClick={() =>
                            changeQuantity(item, item.quantity + 1)
                          }
                          className="h-9 w-9 rounded-full bg-orange-100 font-bold text-orange-700"
                        >
                          +
                        </button>
                      </div>

                      <button
                        onClick={() => handleRemove(item)}
                        className="text-sm font-semibold text-red-500 hover:text-red-700"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Cart total */}
            <div className="mt-6 rounded-2xl bg-white p-5">
              <div className="flex justify-between text-sm text-gray-600">
                <span>Total items</span>
                <span>{cart.total_items}</span>
              </div>

              <div className="mt-3 flex justify-between text-lg font-extrabold">
                <span>Total</span>
                <span className="text-orange-600">
                  ₹{cart.total_inr}
                </span>
              </div>
            </div>

            {/* Backend-connected high-value acknowledgement */}
            {requiresHighValueAck && (
              <div className="mt-4 rounded-2xl border border-orange-300 bg-orange-50 p-5">
                <h3 className="font-bold text-orange-800">
                  ⚠️ High-value cart acknowledgement
                </h3>

                <p className="mt-2 text-sm text-gray-700">
                  Your cart total exceeds ₹2,000. Please review your cart
                  total.
                </p>

                <label className="mt-4 flex cursor-pointer items-start gap-3 text-sm text-gray-800">
                  <input
                    type="checkbox"
                    checked={highValueAcknowledged}
                    onChange={(e) =>
                      handleAcknowledgement(e.target.checked)
                    }
                    className="mt-1 h-4 w-4 accent-orange-500"
                  />

                  <span>
                    I acknowledge that my demo cart total exceeds ₹2,000.
                  </span>
                </label>

                {acknowledgementMessage && (
                  <p className="mt-3 text-sm font-semibold text-green-700">
                    ✓ {acknowledgementMessage}
                  </p>
                )}

                {acknowledgementError && (
                  <p className="mt-3 text-sm font-semibold text-red-600">
                    {acknowledgementError}
                  </p>
                )}
              </div>
            )}

            <p className="mt-4 text-center text-xs text-gray-500">
              Demo cart only. No real order will be placed.
            </p>
          </div>
        </div>
      )}

      {/* Genie Chat Section */}
      <section
        id="genie"
        className="mx-auto max-w-7xl px-5 py-14"
      >
        <div className="flex flex-col items-center justify-between gap-6 rounded-3xl bg-[#29231f] p-9 text-center text-white md:flex-row md:p-12 md:text-left">
          <div>
            <span className="text-4xl">🧞</span>

            <h2 className="mt-4 text-3xl font-extrabold">
              Meet your Twiggy Genie
            </h2>

            <p className="mt-3 max-w-xl text-gray-300">
              Discover dishes and restaurants with an AI assistant that
              respects your dietary preferences.
            </p>
          </div>

          <button
            onClick={() => setChatOpen(true)}
            className="rounded-full bg-orange-500 px-8 py-4 font-bold text-white hover:bg-orange-600"
          >
            Chat with Genie ✨
          </button>
        </div>
      </section>

      {/* Chat Window */}
      {chatOpen && (
        <div className="fixed bottom-5 right-5 z-[70] flex h-[min(650px,85vh)] w-[min(440px,calc(100vw-40px))] flex-col overflow-hidden rounded-3xl border border-orange-100 bg-white shadow-2xl">
          <div className="flex items-center justify-between bg-[#29231f] p-5 text-white">
            <div>
              <h2 className="text-lg font-extrabold">
                🧞 Twiggy Genie
              </h2>
              <p className="text-xs text-gray-300">
                Your AI food assistant
              </p>
            </div>

            <button
              onClick={() => setChatOpen(false)}
              className="rounded-full bg-white/10 px-3 py-2 font-bold"
            >
              ✕
            </button>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto bg-[#fffaf5] p-4">
            {messages.map((message, index) => (
              <div
                key={index}
                className={`flex ${
                  message.role === "user"
                    ? "justify-end"
                    : "justify-start"
                }`}
              >
                <div
                  className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${
                    message.role === "user"
                      ? "bg-orange-500 text-white"
                      : "border border-orange-100 bg-white text-gray-800"
                  }`}
                >
                  {message.content}
                </div>
              </div>
            ))}

            {chatLoading && (
              <div className="rounded-2xl border border-orange-100 bg-white p-3 text-sm text-gray-500">
                Genie is thinking...
              </div>
            )}

            {chatError && (
              <div className="rounded-xl bg-red-50 p-3 text-sm text-red-600">
                {chatError}
              </div>
            )}
          </div>

          <div className="border-t border-orange-100 bg-white p-3">
            <div className="mb-3 flex flex-wrap gap-2">
              {[
                "Veg food under ₹300",
                "Show spicy dishes",
                "Find pizza",
              ].map((suggestion) => (
                <button
                  key={suggestion}
                  disabled={chatLoading || !authToken}
                  onClick={() => handleSendMessage(suggestion)}
                  className="rounded-full border border-orange-200 px-3 py-1.5 text-xs text-orange-700 disabled:opacity-50"
                >
                  {suggestion}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendMessage();
              }}
              className="flex gap-2"
            >
              <input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Tell Genie what you're craving..."
                disabled={chatLoading || !authToken}
                className="min-w-0 flex-1 rounded-xl border border-gray-200 px-4 py-3 text-sm outline-none focus:border-orange-400"
              />

              <button
                type="submit"
                disabled={
                  chatLoading || !authToken || !chatInput.trim()
                }
                className="rounded-xl bg-orange-500 px-5 py-3 font-bold text-white disabled:opacity-50"
              >
                Send
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Footer */}
      <footer className="border-t border-orange-100 bg-white px-5 py-8 text-center text-sm text-gray-500">
        <p className="font-bold text-orange-600">
          🍊 Twiggy Genie
        </p>

        <p className="mt-2">
          Discover food. Follow your cravings. Enjoy every bite.
        </p>

        <p className="mt-3">
          © 2026 Twiggy Genie. All rights reserved.
        </p>
      </footer>
    </main>
  );
}
