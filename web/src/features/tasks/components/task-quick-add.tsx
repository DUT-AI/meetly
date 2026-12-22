'use client';

import { CornerDownLeft, Loader2, Plus, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useGetProjects } from '@/features/projects/api/use-get-projects';
import { useCreateTask } from '@/features/tasks/api/use-create-task';
import { useCreateTaskModal } from '@/features/tasks/hooks/use-create-task-modal';
import { TaskPriority, type TaskStatus } from '@/features/tasks/types';
import { cn } from '@/lib/utils';

interface TaskQuickAddProps {
  status: TaskStatus;
  workspaceId?: string;
  projectId?: string | null;
  variant?: 'list' | 'kanban';
  className?: string;
}

export const TaskQuickAdd = ({ status, workspaceId, projectId, variant = 'list', className }: TaskQuickAddProps) => {
  const [isOpen, setIsOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [selectedProjectId, setSelectedProjectId] = useState<string>(projectId || '');
  const inputRef = useRef<HTMLInputElement>(null);

  const { open: openCreateModal } = useCreateTaskModal();
  const { mutate: createTask, isPending } = useCreateTask();
  const { data: projectsData } = useGetProjects({ workspaceId: workspaceId || '' });

  const projects = useMemo(() => projectsData?.documents ?? [], [projectsData?.documents]);

  useEffect(() => {
    if (projectId) {
      setSelectedProjectId(projectId);
    } else if (!selectedProjectId && projects.length > 0) {
      setSelectedProjectId(projects[0].$id || projects[0].id);
    }
  }, [projectId, projects, selectedProjectId]);

  useEffect(() => {
    if (isOpen) {
      inputRef.current?.focus();
    }
  }, [isOpen]);

  const resolvedProjectId = projectId || selectedProjectId || projects[0]?.$id || projects[0]?.id || '';

  const handleOpen = () => {
    if (!workspaceId || (!resolvedProjectId && projects.length === 0)) {
      openCreateModal(status);
      return;
    }
    setIsOpen(true);
  };

  const handleSubmit = () => {
    const trimmed = title.trim();
    if (!trimmed || !workspaceId || !resolvedProjectId || isPending) return;

    createTask(
      {
        json: {
          name: trimmed,
          status,
          priority: TaskPriority.MEDIUM,
          workspaceId,
          projectId: resolvedProjectId,
          assigneeIds: [],
          labels: [],
        },
      },
      {
        onSuccess: () => {
          setTitle('');
          setTimeout(() => inputRef.current?.focus(), 0);
        },
      },
    );
  };

  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={handleOpen}
        className={cn(
          'flex w-full cursor-pointer items-center gap-1.5 rounded-md text-xs font-medium text-neutral-500 transition hover:bg-neutral-200/60 hover:text-neutral-900',
          variant === 'kanban' ? 'mt-1 px-2.5 py-2' : 'px-3 py-2 hover:bg-neutral-100',
          className,
        )}
      >
        <Plus className="size-3.5" />
        <span>Thêm công việc</span>
      </button>
    );
  }

  return (
    <div
      className={cn(
        'rounded-lg border border-primary/40 bg-white shadow-xs',
        variant === 'kanban' ? 'mt-1.5 p-2.5' : 'mx-2 my-1.5 p-2',
        className,
      )}
    >
      <div className="flex items-center gap-2">
        <input
          ref={inputRef}
          type="text"
          value={title}
          disabled={isPending}
          onChange={(e) => setTitle(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              handleSubmit();
            } else if (e.key === 'Escape') {
              e.preventDefault();
              setIsOpen(false);
              setTitle('');
            }
          }}
          placeholder="Nhập tên công việc rồi nhấn Enter..."
          className="h-7 w-full bg-transparent text-xs font-medium text-neutral-900 placeholder:text-neutral-400 focus:outline-none"
        />

        {isPending && <Loader2 className="size-3.5 shrink-0 animate-spin text-muted-foreground" />}
      </div>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-neutral-100 pt-2">
        {!projectId && projects.length > 1 ? (
          <Select value={resolvedProjectId} onValueChange={setSelectedProjectId} disabled={isPending}>
            <SelectTrigger className="h-6 w-auto max-w-[160px] gap-1 px-2 text-[11px]">
              <SelectValue placeholder="Chọn dự án" />
            </SelectTrigger>
            <SelectContent>
              {projects.map((p) => {
                const pid = p.$id || p.id;
                return (
                  <SelectItem key={pid} value={pid} className="text-xs">
                    {p.name}
                  </SelectItem>
                );
              })}
            </SelectContent>
          </Select>
        ) : (
          <span className="text-[11px] text-muted-foreground">Enter để lưu · Esc để hủy</span>
        )}

        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="xs"
            disabled={isPending}
            className="h-6 px-2 text-[11px]"
            onClick={() => {
              setIsOpen(false);
              setTitle('');
            }}
          >
            <X className="mr-0.5 size-3" />
            Hủy
          </Button>
          <Button
            type="button"
            size="xs"
            disabled={isPending || !title.trim() || !resolvedProjectId}
            className="h-6 gap-1 px-2.5 text-[11px]"
            onClick={handleSubmit}
          >
            <span>Thêm</span>
            <CornerDownLeft className="size-3" />
          </Button>
        </div>
      </div>
    </div>
  );
};
