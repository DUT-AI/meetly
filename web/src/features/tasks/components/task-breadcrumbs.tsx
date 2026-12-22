'use client';

import { Archive, ArchiveRestore, Check, ChevronRight, Link2, Trash2 } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { ProjectAvatar } from '@/features/projects/components/project-avatar';
import type { Project } from '@/features/projects/types';
import { useDeleteTask } from '@/features/tasks/api/use-delete-task';
import { useUpdateTask } from '@/features/tasks/api/use-update-task';
import { TaskKeyBadge } from '@/features/tasks/components/task-property-pickers';
import type { Task } from '@/features/tasks/types';
import { useWorkspaceId } from '@/features/workspaces/hooks/use-workspace-id';
import { useConfirm } from '@/hooks/use-confirm';

interface TaskBreadcrumbsProps {
  project?: Project;
  task: Task;
}

export const TaskBreadcrumbs = ({ project, task }: TaskBreadcrumbsProps) => {
  const router = useRouter();
  const workspaceId = useWorkspaceId();
  const [copiedLink, setCopiedLink] = useState(false);

  const [ConfirmDialog, confirm] = useConfirm(
    'Xóa công việc?',
    'Hành động này không thể hoàn tác. Bạn có chắc chắn muốn xóa công việc này?',
    'destructive',
  );

  const { mutate: deleteTask, isPending: isDeleting } = useDeleteTask();
  const { mutate: updateTask, isPending: isUpdating } = useUpdateTask();

  const resolvedTaskId = task.id || task.$id;
  const resolvedWorkspaceId = task.workspaceId || task.workspace_id || workspaceId;
  const isArchived = Boolean(task.archivedAt || task.archived_at);

  const handleCopyLink = () => {
    if (typeof window === 'undefined' || !resolvedWorkspaceId || !resolvedTaskId) return;
    const url = `${window.location.origin}/workspaces/${resolvedWorkspaceId}/tasks/${resolvedTaskId}`;
    navigator.clipboard.writeText(url).then(() => {
      setCopiedLink(true);
      toast.success('Đã sao chép liên kết công việc.');
      setTimeout(() => setCopiedLink(false), 1800);
    });
  };

  const handleToggleArchive = () => {
    if (!resolvedTaskId) return;
    updateTask({
      param: { taskId: resolvedTaskId },
      json: { archived: !isArchived },
    });
  };

  const handleDeleteTask = async () => {
    const ok = await confirm();
    if (!ok) return;

    deleteTask(
      { param: { taskId: resolvedTaskId } },
      {
        onSuccess: () => {
          router.push(`/workspaces/${resolvedWorkspaceId}/tasks`);
        },
      },
    );
  };

  return (
    <div className="flex items-center justify-between gap-2">
      <ConfirmDialog />

      <div className="flex min-w-0 items-center gap-x-2">
        {project ? (
          <>
            <Link
              href={`/workspaces/${resolvedWorkspaceId}/projects/${project.$id || project.id}`}
              className="inline-flex min-w-0 items-center gap-x-2 rounded-md px-1.5 py-1 text-sm font-medium text-muted-foreground transition hover:bg-neutral-100 hover:text-neutral-900"
            >
              <ProjectAvatar name={project.name} image={project.imageUrl} className="size-5 shrink-0" fallbackClassName="text-[10px]" />
              <span className="truncate">{project.name}</span>
            </Link>
            <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
          </>
        ) : (
          <>
            <Link
              href={`/workspaces/${resolvedWorkspaceId}/tasks`}
              className="rounded-md px-1.5 py-1 text-sm font-medium text-muted-foreground transition hover:bg-neutral-100 hover:text-neutral-900"
            >
              Công việc
            </Link>
            <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
          </>
        )}

        <TaskKeyBadge identifier={task.identifier} />

        <p className="truncate text-sm font-semibold text-neutral-900">{task.name}</p>

        {isArchived && (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
            <Archive className="size-3" />
            Đã lưu trữ
          </span>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-8 gap-1.5 text-xs"
          title="Sao chép liên kết"
          onClick={handleCopyLink}
        >
          {copiedLink ? <Check className="size-3.5 text-emerald-600" /> : <Link2 className="size-3.5" />}
          <span className="hidden sm:inline">{copiedLink ? 'Đã chép' : 'Sao chép link'}</span>
        </Button>

        <Button
          type="button"
          disabled={isUpdating}
          onClick={handleToggleArchive}
          variant="outline"
          size="sm"
          className="h-8 gap-1.5 text-xs text-amber-700 hover:bg-amber-50 hover:text-amber-800"
          title={isArchived ? 'Khôi phục từ lưu trữ' : 'Lưu trữ công việc'}
        >
          {isArchived ? <ArchiveRestore className="size-3.5" /> : <Archive className="size-3.5" />}
          <span className="hidden sm:inline">{isArchived ? 'Khôi phục' : 'Lưu trữ'}</span>
        </Button>

        <Button
          type="button"
          disabled={isDeleting}
          onClick={handleDeleteTask}
          variant="outline"
          size="sm"
          className="h-8 gap-1.5 border-rose-200 text-xs text-rose-600 hover:bg-rose-50 hover:text-rose-700"
          title="Xóa công việc"
        >
          <Trash2 className="size-3.5" />
          <span className="hidden sm:inline">Xóa</span>
        </Button>
      </div>
    </div>
  );
};
