'use client';

import { Check, RotateCcw, SlidersHorizontal } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { type TaskDisplayProperties } from '@/features/tasks/hooks/use-task-display-properties';
import { cn } from '@/lib/utils';

interface TaskDisplayMenuProps {
  displayProperties: TaskDisplayProperties;
  onToggle: (key: keyof TaskDisplayProperties) => void;
  onReset: () => void;
  hiddenCount: number;
  hideProjectOption?: boolean;
}

const DISPLAY_OPTIONS: Array<{ key: keyof TaskDisplayProperties; label: string }> = [
  { key: 'project', label: 'Dự án' },
  { key: 'labels', label: 'Nhãn' },
  { key: 'priority', label: 'Độ ưu tiên' },
  { key: 'dueDate', label: 'Hạn chót' },
  { key: 'assignee', label: 'Người thực hiện' },
];

export const TaskDisplayMenu = ({ displayProperties, onToggle, onReset, hiddenCount, hideProjectOption = false }: TaskDisplayMenuProps) => {
  const options = hideProjectOption ? DISPLAY_OPTIONS.filter((opt) => opt.key !== 'project') : DISPLAY_OPTIONS;

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button type="button" variant="outline" size="sm" className="h-8 gap-1.5 px-2.5 text-xs font-medium">
          <SlidersHorizontal className="size-3.5 text-neutral-500" />
          <span>Hiển thị</span>
          {hiddenCount > 0 && (
            <span className="inline-flex size-4 items-center justify-center rounded-full bg-neutral-200 text-[10px] font-semibold text-neutral-700">
              {options.length - options.filter((o) => !displayProperties[o.key]).length}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-64 p-3">
        <div className="mb-2.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-neutral-900">Thuộc tính hiển thị</span>
          {hiddenCount > 0 && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex cursor-pointer items-center gap-1 text-[11px] font-medium text-muted-foreground transition hover:text-neutral-900"
            >
              <RotateCcw className="size-3" />
              Mặc định
            </button>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5">
          {options.map((option) => {
            const isActive = displayProperties[option.key];
            return (
              <button
                key={option.key}
                type="button"
                onClick={() => onToggle(option.key)}
                className={cn(
                  'inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition',
                  isActive
                    ? 'border-primary/30 bg-primary/10 text-primary'
                    : 'border-neutral-200 bg-white text-neutral-500 hover:bg-neutral-50 hover:text-neutral-700',
                )}
              >
                {isActive && <Check className="size-3" />}
                <span>{option.label}</span>
              </button>
            );
          })}
        </div>
      </PopoverContent>
    </Popover>
  );
};
