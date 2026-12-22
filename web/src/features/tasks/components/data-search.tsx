'use client';

import { SearchIcon } from 'lucide-react';
import { type RefObject, useEffect, useState } from 'react';

import { Input } from '@/components/ui/input';
import { useTaskFilters } from '@/features/tasks/hooks/use-task-filters';
import { useDebounce } from '@/hooks/use-debounce';

interface DataSearchProps {
  inputRef?: RefObject<HTMLInputElement | null>;
}

export const DataSearch = ({ inputRef }: DataSearchProps) => {
  const [{ search }, setFilters] = useTaskFilters();
  const [value, setValue] = useState(search ?? '');

  const debouncedValue = useDebounce(value);

  useEffect(() => {
    setValue(search ?? '');
  }, [search]);

  useEffect(() => {
    const currentSearch = search ?? '';
    const trimmed = debouncedValue.trim();
    if (trimmed !== currentSearch) {
      setFilters({ search: trimmed.length > 0 ? trimmed : null });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedValue]);

  return (
    <div className="relative w-full lg:w-[260px]">
      <SearchIcon className="pointer-events-none absolute left-2.5 top-2 size-4 text-muted-foreground" />

      <Input
        ref={inputRef}
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            e.currentTarget.blur();
          }
        }}
        placeholder="Tìm công việc..."
        className="h-8 w-full pl-8 pr-8 text-xs"
      />

      {!value && (
        <kbd className="pointer-events-none absolute right-2 top-1.5 hidden rounded border border-neutral-200 bg-neutral-50 px-1.5 py-0.5 text-[10px] font-medium text-neutral-400 sm:inline-block">
          /
        </kbd>
      )}
    </div>
  );
};
