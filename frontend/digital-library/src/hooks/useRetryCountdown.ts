// src/hooks/useRetryCountdown.ts

import { useEffect, useState } from "react";
import type { ProcessingInfo } from "@/types/ai";
import { secondsUntil } from "@/utils/processing";

/**
 * Counts down from the server's own retry_at/server_time pair, so a skewed
 * client clock cannot shift the schedule. Re-derives on every poll; the timer
 * is cleared on document change and unmount.
 */
export function useRetryCountdown(processing?: ProcessingInfo | null): number | null {
  const retryAt = processing?.retry_at ?? null;
  const serverTime = processing?.server_time ?? null;
  const [seconds, setSeconds] = useState<number | null>(() => secondsUntil(retryAt, serverTime));

  useEffect(() => {
    setSeconds(secondsUntil(retryAt, serverTime));
    if (!retryAt) return;
    const timer = window.setInterval(() => {
      setSeconds((value) => (value === null ? null : Math.max(0, value - 1)));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [retryAt, serverTime]);

  return seconds;
}
