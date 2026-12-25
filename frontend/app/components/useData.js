// Load one address; say whether it is still loading or failed.
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";

export function useData(path) {
  const [state, setState] = useState({ data: null, error: "", loading: true });

  const reload = useCallback(async () => {
    if (!path) return setState({ data: null, error: "", loading: false });
    try {
      const data = await (await api(path)).json();
      setState({ data, error: "", loading: false });
    } catch (failure) {
      setState({ data: null, error: failure.message, loading: false });
    }
  }, [path]);

  useEffect(() => {
    setState({ data: null, error: "", loading: true });
    reload();
  }, [reload]);

  return { ...state, reload };
}
