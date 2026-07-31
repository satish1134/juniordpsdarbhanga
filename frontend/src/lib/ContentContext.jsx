import React, { createContext, useContext, useEffect, useState, useCallback, useMemo } from "react";
import { fetchContent } from "./api";
import { logError } from "./logger";
import * as mock from "../mock";

const DEFAULTS = {
  school_info: mock.schoolInfo,
  hero_slides: mock.heroSlides,
  principal: mock.principalMessage,
  gallery: mock.galleryImages,
  testimonials: mock.testimonials,
  fee_structure: mock.feeStructure,
  calendar_events: mock.calendarEvents,
};

const ContentContext = createContext({
  content: DEFAULTS,
  refresh: () => {},
  loading: false,
});

export const useContent = () => useContext(ContentContext);

export const ContentProvider = ({ children }) => {
  const [content, setContent] = useState(DEFAULTS);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const r = await fetchContent();
      setContent((prev) => ({ ...prev, ...(r.data || {}) }));
    } catch (err) {
      logError("Failed to load site content, using defaults:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Memoize the context value so consumers don't re-render on unrelated state changes
  const value = useMemo(() => ({ content, refresh, loading }), [content, refresh, loading]);

  return <ContentContext.Provider value={value}>{children}</ContentContext.Provider>;
};
