'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';

export interface TaskDisplayProperties {
  project: boolean;
  labels: boolean;
  priority: boolean;
  dueDate: boolean;
  assignee: boolean;
}

export const DEFAULT_TASK_DISPLAY_PROPERTIES: TaskDisplayProperties = {
  project: true,
  labels: true,
  priority: true,
  dueDate: true,
  assignee: true,
};

const STORAGE_KEY = 'meetly:task-display-properties';

export const useTaskDisplayProperties = () => {
  const [displayProperties, setDisplayProperties] = useState<TaskDisplayProperties>(DEFAULT_TASK_DISPLAY_PROPERTIES);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as Partial<TaskDisplayProperties>;
      setDisplayProperties({
        ...DEFAULT_TASK_DISPLAY_PROPERTIES,
        ...parsed,
      });
    } catch {
      // Ignore invalid storage entries
    }
  }, []);

  const toggleProperty = useCallback((key: keyof TaskDisplayProperties) => {
    setDisplayProperties((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage errors
      }
      return next;
    });
  }, []);

  const resetDisplayProperties = useCallback(() => {
    setDisplayProperties(DEFAULT_TASK_DISPLAY_PROPERTIES);
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
  }, []);

  const hiddenCount = useMemo(() => {
    return Object.values(displayProperties).filter((visible) => !visible).length;
  }, [displayProperties]);

  return {
    displayProperties,
    toggleProperty,
    resetDisplayProperties,
    hiddenCount,
  };
};
