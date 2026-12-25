// Live tracking: put each new order status into the chat.
import { useCallback, useRef } from "react";
import { api, readEvents } from "../api";
import { sound } from "./sounds";

const STATUS_TEXT = {
  ACCEPTED: "was accepted by the restaurant", PREPARING: "is being prepared",
  OUT_FOR_DELIVERY: "is out for delivery", DELIVERED: "has been delivered",
  CANCELLED: "was cancelled",
};

export function useOrderTracking(announce, onOrder) {
  const watching = useRef(false);
  const lastStatus = useRef(new Map());

  return useCallback(async () => {
    if (watching.current) return; // one connection is enough
    watching.current = true;
    try {
      await readEvents(await api("/api/orders/events"), ({ id, status }) => {
        const before = lastStatus.current.get(id);
        if (before === status) return;
        // Only a change seen live makes a noise, not the first look at old orders.
        if (before) sound(status === "DELIVERED" ? "delivered" : status === "CANCELLED" ? "no" : "moved");
        lastStatus.current.set(id, status);
        onOrder({ id, status });
        // "placed" is already said in the chat
        if (STATUS_TEXT[status]) announce(`Order #${id} ${STATUS_TEXT[status]}.`);
      });
    } catch {
      // Lost connection: the next message starts watching again.
    }
    watching.current = false;
  }, [announce, onOrder]);
}
