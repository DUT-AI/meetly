'use client';

import { Loader2, Pencil } from 'lucide-react';
import { useEffect, useState } from 'react';

import { DottedSeparator } from '@/components/dotted-separator';
import { PageError } from '@/components/page-error';
import { PageLoader } from '@/components/page-loader';
import { Button } from '@/components/ui/button';
import { RichTextEditor, RichTextViewer } from '@/components/ui/rich-text-editor';
import { AssetAttachmentSection } from '@/features/assets';
import { useGetTask } from '@/features/tasks/api/use-get-task';
import { useUpdateTask } from '@/features/tasks/api/use-update-task';
import { TaskBreadcrumbs } from '@/features/tasks/components/task-breadcrumbs';
import { TaskComments } from '@/features/tasks/components/task-comments';
import { TaskOverview } from '@/features/tasks/components/task-overview';
import { useTaskId } from '@/features/tasks/hooks/use-task-id';

export const TaskIdClient = () => {
  const taskId = useTaskId();

  const { data: task, isLoading } = useGetTask({ taskId });
  const { mutate: updateTask, isPending: isUpdating } = useUpdateTask();

  const [titleValue, setTitleValue] = useState('');
  const [isEditingDesc, setIsEditingDesc] = useState(false);
  const [descValue, setDescValue] = useState('');

  useEffect(() => {
    if (task) {
      setTitleValue(task.name || '');
      setDescValue(task.description || '');
      setIsEditingDesc(false);
    }
  }, [task?.id, task?.$id, task?.name, task?.description]); // eslint-disable-line react-hooks/exhaustive-deps

  if (isLoading) return <PageLoader />;

  if (!task) return <PageError message="Không tìm thấy công việc." />;

  const resolvedTaskId = task.id || task.$id;
  const resolvedWorkspaceId = task.workspaceId || task.workspace_id || '';

  const handleSaveTitle = () => {
    const trimmed = titleValue.trim();
    if (!trimmed) {
      setTitleValue(task.name);
      return;
    }
    if (trimmed === task.name) return;

    updateTask({
      param: { taskId: resolvedTaskId },
      json: { name: trimmed },
      silent: true,
    });
  };

  const handleSaveDesc = () => {
    updateTask(
      {
        param: { taskId: resolvedTaskId },
        json: { description: descValue },
        silent: true,
      },
      {
        onSuccess: () => setIsEditingDesc(false),
      },
    );
  };

  return (
    <div className="flex flex-col gap-y-5">
      <TaskBreadcrumbs project={task.project} task={task} />

      <DottedSeparator />

      {/* Plane-style 2-Column Layout */}
      <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
        {/* Left Main Content */}
        <div className="min-w-0 flex-1 space-y-6">
          {/* Inline Editable Title + Description Card */}
          <div className="rounded-xl border border-neutral-200/80 bg-white p-5 shadow-xs space-y-5">
            <div className="flex items-start gap-2">
              <input
                type="text"
                value={titleValue}
                onChange={(e) => setTitleValue(e.target.value)}
                onBlur={handleSaveTitle}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.currentTarget.blur();
                  } else if (e.key === 'Escape') {
                    setTitleValue(task.name);
                    e.currentTarget.blur();
                  }
                }}
                placeholder="Tên công việc..."
                className="w-full rounded-md border border-transparent bg-transparent px-1.5 py-1 text-2xl font-bold text-neutral-900 transition hover:border-neutral-200 focus:border-input focus:bg-white focus:outline-none focus:ring-1 focus:ring-ring"
              />
              {isUpdating && (
                <span className="mt-2 inline-flex shrink-0 items-center gap-1 rounded-full bg-neutral-100 px-2 py-0.5 text-[11px] text-muted-foreground">
                  <Loader2 className="size-3 animate-spin" />
                  Đang lưu...
                </span>
              )}
            </div>

            {/* TipTap Description */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-neutral-800">Mô tả</h3>
                {!isEditingDesc && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="xs"
                    className="h-7 gap-1 px-2 text-xs text-neutral-600"
                    onClick={() => {
                      setDescValue(task.description || '');
                      setIsEditingDesc(true);
                    }}
                  >
                    <Pencil className="size-3" />
                    Chỉnh sửa
                  </Button>
                )}
              </div>

              {isEditingDesc ? (
                <div className="space-y-2.5">
                  <RichTextEditor
                    autoFocus
                    value={descValue}
                    onChange={setDescValue}
                    placeholder="Thêm mô tả chi tiết, checklist hoặc liên kết tài liệu..."
                    minHeightClassName="min-h-[200px]"
                    disabled={isUpdating}
                  />
                  <div className="flex items-center justify-end gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={isUpdating}
                      onClick={() => {
                        setDescValue(task.description || '');
                        setIsEditingDesc(false);
                      }}
                    >
                      Hủy
                    </Button>
                    <Button type="button" size="sm" disabled={isUpdating} onClick={handleSaveDesc}>
                      {isUpdating ? 'Đang lưu...' : 'Lưu mô tả'}
                    </Button>
                  </div>
                </div>
              ) : (
                <div
                  onClick={(e) => {
                    const target = e.target as HTMLElement;
                    if (target.closest('a') || target.closest('input')) return;
                    setDescValue(task.description || '');
                    setIsEditingDesc(true);
                  }}
                  className="cursor-text rounded-lg border border-transparent bg-neutral-50/70 p-4 transition hover:border-neutral-200 hover:bg-neutral-50"
                  title="Nhấn để chỉnh sửa mô tả"
                >
                  <RichTextViewer
                    content={task.description}
                    emptyFallback={
                      <span className="text-sm italic text-muted-foreground">Chưa có mô tả. Nhấn vào đây để thêm mô tả công việc...</span>
                    }
                  />
                </div>
              )}
            </div>
          </div>

          {/* Attachments */}
          <AssetAttachmentSection
            workspaceId={resolvedWorkspaceId}
            entityType="TASK"
            entityId={resolvedTaskId}
            title="Tài liệu & Tệp đính kèm"
          />

          {/* Comments */}
          <TaskComments taskId={resolvedTaskId} workspaceId={resolvedWorkspaceId} />
        </div>

        {/* Right Sticky Properties Sidebar */}
        <TaskOverview task={task} />
      </div>
    </div>
  );
};
