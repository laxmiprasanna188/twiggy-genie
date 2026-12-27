
"use client";

import { useEffect, useState } from "react";
import { fetchRestaurants } from "@/lib/api";

export default function TestApiPage() {
  const [restaurants, setRestaurants] = useState<any[]>([]);
  const [message, setMessage] = useState("Connecting to backend...");

  useEffect(() => {
    async function testConnection() {
      try {
        const tokenResponse = await fetch(
          "http://127.0.0.1:8000/api/eval/token",
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
            },
            body: JSON.stringify({
              city: "Hyderabad",
              diet: "veg",
              allergens: [],
              budget: 2000,
            }),
          }
        );

        if (!tokenResponse.ok) {
          throw new Error("Could not generate test token");
        }

        const tokenData = await tokenResponse.json();
        const data = await fetchRestaurants(tokenData.token);

        setRestaurants(data.restaurants || []);
        setMessage("Backend connected successfully!");
      } catch (error) {
        setMessage(
          error instanceof Error ? error.message : "Connection failed"
        );
      }
    }

    testConnection();
  }, []);

  return (
    <main className="min-h-screen bg-orange-50 p-8">
      <h1 className="mb-4 text-3xl font-bold">Twiggy Genie API Test</h1>
      <p className="mb-6">{message}</p>

      <h2 className="mb-3 text-xl font-semibold">
        Restaurants in Hyderabad: {restaurants.length}
      </h2>

      <div className="grid gap-4 md:grid-cols-2">
        {restaurants.map((restaurant) => (
          <div
            key={restaurant.id}
            className="rounded-xl bg-white p-4 shadow"
          >
            <h3 className="font-bold">{restaurant.name}</h3>
            <p>{restaurant.cuisine}</p>
            <p>Rating: {restaurant.rating}</p>
          </div>
        ))}
      </div>
    </main>
  );
}
