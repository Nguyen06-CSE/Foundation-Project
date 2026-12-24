import { useEffect, useState } from "react";
import api from "@/services/api";

// Only send credentials to the API for an ID-scoped URL emitted by the backend.
export function useDocumentAsset(path?: string | null) {
  const [result, setResult] = useState<{ path: string; url?: string }>();
  useEffect(() => {
    if (!path || !/^documents\/\d+\/content\/(personal|\d+)\/(thumbnail|file)(\?v=[\w-]+)?$/.test(path)) return;
    const controller = new AbortController();
    let objectUrl = "";
    api.get<Blob>(path, { responseType: "blob", signal: controller.signal, timeout: 60000 })
      .then(({ data }) => {
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(data);
        setResult({ path, url: objectUrl });
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ path });
      });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path]);
  return result && result.path === path ? result : undefined;
}
