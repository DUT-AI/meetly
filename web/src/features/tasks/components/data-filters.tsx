'use client';

import { format } from 'date-fns';
import {
  AlertTriangle,
  Archive,
  ArrowDown,
  ArrowUp,
  Calendar as CalendarIcon,
  Check,
  Circle,
  CircleCheck,
  CircleDashed,
  CircleDot,
  CircleDotDashed,
  Folder,
  ListFilter,
  Minus,
  UserIcon,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';

import { DatePicker } from '@/components/date-picker';
import { Button } from '@/components/ui/button';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { useGetMembers } from '@/features/members/api/use-get-members';
import { MemberAvatar } from '@/features/members/components/member-avatar';
import { useGetProjects } from '@/features/projects/api/use-get-projects';
import { ProjectAvatar } from '@/features/projects/components/project-avatar';
import { getDeterministicLabelColor } from '@/features/tasks/components/task-labels';
import { useTaskFilters } from '@/features/tasks/hooks/use-task-filters';
import { TaskPriority, TaskStatus } from '@/features/tasks/types';
import { useGetLabels } from '@/features/workspaces/api/use-get-labels';
import { useWorkspaceId } from '@/features/workspaces/hooks/use-workspace-id';
import { cn } from '@/lib/utils';

const STATUS_OPTIONS: Array<{ value: TaskStatus; label: string; icon: typeof Circle; iconClassName: string }> = [
  { value: TaskStatus.BACKLOG, label: 'Backlog', icon: CircleDashed, iconClassName: 'text-pink-500' },
  { value: TaskStatus.TODO, label: 'Todo', icon: Circle, iconClassName: 'text-red-500' },
  { value: TaskStatus.IN_PROGRESS, label: 'In Progress', icon: CircleDotDashed, iconClassName: 'text-amber-500' },
  { value: TaskStatus.IN_REVIEW, label: 'In Review', icon: CircleDot, iconClassName: 'text-blue-500' },
  { value: TaskStatus.DONE, label: 'Done', icon: CircleCheck, iconClassName: 'text-emerald-500' },
];

const PRIORITY_OPTIONS: Array<{ value: TaskPriority; label: string; icon: typeof Minus; iconClassName: string }> = [
  { value: TaskPriority.URGENT, label: 'Khẩn cấp', icon: AlertTriangle, iconClassName: 'text-red-500' },
  { value: TaskPriority.HIGH, label: 'Cao', icon: ArrowUp, iconClassName: 'text-orange-500' },
  { value: TaskPriority.MEDIUM, label: 'Trung bình', icon: Minus, iconClassName: 'text-blue-500' },
  { value: TaskPriority.LOW, label: 'Thấp', icon: ArrowDown, iconClassName: 'text-slate-500' },
];

interface DataFiltersProps {
  hideProjectFilter?: boolean;
}

export const DataFilters = ({ hideProjectFilter = false }: DataFiltersProps) => {
  const workspaceId = useWorkspaceId();
  const [open, setOpen] = useState(false);

  const { data: projects } = useGetProjects({ workspaceId });
  const { data: members } = useGetMembers({ workspaceId });
  const { data: workspaceLabels } = useGetLabels({ workspaceId });

  const [{ status, priority, assigneeId, projectId, labels, dueDate, includeArchived }, setFilters] = useTaskFilters();

  const selectedStatuses = useMemo(() => status ?? [], [status]);
  const selectedPriorities = useMemo(() => priority ?? [], [priority]);
  const selectedAssignees = useMemo(() => assigneeId ?? [], [assigneeId]);
  const selectedLabels = useMemo(() => labels ?? [], [labels]);

  const activeFilterCount = useMemo(() => {
    let count = 0;
    count += selectedStatuses.length;
    count += selectedPriorities.length;
    count += selectedAssignees.length;
    if (!hideProjectFilter && projectId) count += 1;
    count += selectedLabels.length;
    if (dueDate) count += 1;
    if (includeArchived) count += 1;
    return count;
  }, [
    selectedStatuses.length,
    selectedPriorities.length,
    selectedAssignees.length,
    hideProjectFilter,
    projectId,
    selectedLabels.length,
    dueDate,
    includeArchived,
  ]);

  const handleClearAll = () => {
    setFilters({
      status: null,
      priority: null,
      assigneeId: null,
      projectId: hideProjectFilter ? projectId : null,
      labels: null,
      dueDate: null,
      includeArchived: false,
    });
  };

  const toggleStatus = (val: TaskStatus) => {
    const next = selectedStatuses.includes(val) ? selectedStatuses.filter((s) => s !== val) : [...selectedStatuses, val];
    setFilters({ status: next.length > 0 ? next : null });
  };

  const togglePriority = (val: TaskPriority) => {
    const next = selectedPriorities.includes(val) ? selectedPriorities.filter((p) => p !== val) : [...selectedPriorities, val];
    setFilters({ priority: next.length > 0 ? next : null });
  };

  const toggleAssignee = (val: string) => {
    const next = selectedAssignees.includes(val) ? selectedAssignees.filter((a) => a !== val) : [...selectedAssignees, val];
    setFilters({ assigneeId: next.length > 0 ? next : null });
  };

  const toggleLabel = (labelName: string) => {
    const next = selectedLabels.includes(labelName) ? selectedLabels.filter((l) => l !== labelName) : [...selectedLabels, labelName];
    setFilters({ labels: next.length > 0 ? next : null });
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className={cn(
            'h-8 gap-1.5 px-2.5 text-xs font-medium',
            activeFilterCount > 0 && 'border-primary/40 bg-primary/5 text-primary hover:bg-primary/10',
          )}
        >
          <ListFilter className="size-3.5" />
          <span>Bộ lọc</span>
          {activeFilterCount > 0 && (
            <span className="inline-flex min-w-[18px] items-center justify-center rounded-full bg-primary px-1 text-[10px] font-semibold text-white">
              {activeFilterCount}
            </span>
          )}
        </Button>
      </PopoverTrigger>

      <PopoverContent align="end" className="w-[340px] p-0">
        {/* Header */}
        <div className="flex items-center justify-between border-b px-3.5 py-2.5">
          <span className="text-xs font-semibold text-neutral-900">Lọc công việc</span>
          {activeFilterCount > 0 && (
            <button
              type="button"
              onClick={handleClearAll}
              className="cursor-pointer text-[11px] font-medium text-rose-600 transition hover:underline"
            >
              Xóa tất cả
            </button>
          )}
        </div>

        {/* Scrollable Filter Sections */}
        <div className="custom-scrollbar max-h-[460px] space-y-4 overflow-y-auto p-3.5">
          {/* Status (Multi-select) */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Trạng thái</span>
            <div className="flex flex-wrap gap-1.5">
              {STATUS_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const isSelected = selectedStatuses.includes(opt.value);
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => toggleStatus(opt.value)}
                    className={cn(
                      'inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 text-xs font-medium transition',
                      isSelected
                        ? 'border-primary/40 bg-primary/10 text-primary'
                        : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
                    )}
                  >
                    <Icon className={cn('size-3.5', opt.iconClassName)} />
                    <span>{opt.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Priority (Multi-select) */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Độ ưu tiên</span>
            <div className="flex flex-wrap gap-1.5">
              {PRIORITY_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const isSelected = selectedPriorities.includes(opt.value);
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => togglePriority(opt.value)}
                    className={cn(
                      'inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 text-xs font-medium transition',
                      isSelected
                        ? 'border-primary/40 bg-primary/10 text-primary'
                        : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
                    )}
                  >
                    <Icon className={cn('size-3.5', opt.iconClassName)} />
                    <span>{opt.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Assignee (Multi-select) */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Người thực hiện</span>
            <div className="max-h-32 space-y-0.5 overflow-y-auto rounded-md border border-neutral-100 p-1">
              {(members?.documents ?? []).length === 0 ? (
                <p className="py-2 text-center text-xs text-muted-foreground">Không có thành viên.</p>
              ) : (
                (members?.documents ?? []).map((member) => {
                  const mId = member.$id || member.id;
                  const isSelected = selectedAssignees.includes(mId);
                  return (
                    <button
                      key={mId}
                      type="button"
                      onClick={() => toggleAssignee(mId)}
                      className={cn(
                        'flex w-full cursor-pointer items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs transition hover:bg-neutral-100',
                        isSelected && 'bg-primary/10 font-medium text-primary',
                      )}
                    >
                      <span className="flex min-w-0 items-center gap-2">
                        <MemberAvatar
                          name={member.name}
                          image={member.avatarUrl || member.avatar_url || undefined}
                          className="size-5 shrink-0"
                          fallbackClassName="text-[9px]"
                        />
                        <span className="truncate">{member.name}</span>
                      </span>
                      {isSelected && <Check className="size-3.5 shrink-0" />}
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Project */}
          {!hideProjectFilter && (
            <div className="space-y-1.5">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Dự án</span>
              <div className="max-h-32 space-y-0.5 overflow-y-auto rounded-md border border-neutral-100 p-1">
                {(projects?.documents ?? []).length === 0 ? (
                  <p className="py-2 text-center text-xs text-muted-foreground">Không có dự án.</p>
                ) : (
                  (projects?.documents ?? []).map((project) => {
                    const pId = project.$id || project.id;
                    const isSelected = projectId === pId;
                    return (
                      <button
                        key={pId}
                        type="button"
                        onClick={() => setFilters({ projectId: isSelected ? null : pId })}
                        className={cn(
                          'flex w-full cursor-pointer items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs transition hover:bg-neutral-100',
                          isSelected && 'bg-primary/10 font-medium text-primary',
                        )}
                      >
                        <span className="flex min-w-0 items-center gap-2">
                          <ProjectAvatar
                            name={project.name}
                            image={project.imageUrl}
                            className="size-5 shrink-0"
                            fallbackClassName="text-[9px]"
                          />
                          <span className="truncate">{project.name}</span>
                        </span>
                        {isSelected && <Check className="size-3.5 shrink-0" />}
                      </button>
                    );
                  })
                )}
              </div>
            </div>
          )}

          {/* Labels (Multi-select) */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Nhãn</span>
            {(workspaceLabels ?? []).length === 0 ? (
              <p className="text-xs italic text-muted-foreground">Chưa có nhãn trong phòng ban.</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {(workspaceLabels ?? []).map((lbl) => {
                  const isSelected = selectedLabels.includes(lbl.name);
                  const color = lbl.color || getDeterministicLabelColor(lbl.name);
                  return (
                    <button
                      key={lbl.id}
                      type="button"
                      onClick={() => toggleLabel(lbl.name)}
                      className={cn(
                        'inline-flex cursor-pointer items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition',
                        isSelected
                          ? 'border-primary/40 bg-primary/10 text-primary'
                          : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
                      )}
                    >
                      <span className="size-2 shrink-0 rounded-full" style={{ backgroundColor: color }} />
                      <span>{lbl.name}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Due Date */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Hạn chót</span>
            <DatePicker
              placeholder="Chọn ngày hết hạn"
              className="h-8 w-full text-xs"
              value={dueDate ? new Date(dueDate) : undefined}
              onChange={(date) => {
                setFilters({ dueDate: date ? date.toISOString() : null });
              }}
              showReset
            />
          </div>

          {/* Archived Toggle */}
          <div className="border-t pt-3">
            <button
              type="button"
              onClick={() => setFilters({ includeArchived: !includeArchived })}
              className={cn(
                'flex w-full cursor-pointer items-center justify-between rounded-md border px-2.5 py-1.5 text-xs font-medium transition',
                includeArchived
                  ? 'border-primary/40 bg-primary/10 text-primary'
                  : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
              )}
            >
              <span className="inline-flex items-center gap-2">
                <Archive className="size-3.5" />
                Hiển thị công việc đã lưu trữ
              </span>
              {includeArchived && <Check className="size-3.5" />}
            </button>
          </div>
        </div>
      </PopoverContent>
    </Popover>
  );
};

interface AppliedFilterChipsProps {
  hideProjectFilter?: boolean;
}

export const AppliedFilterChips = ({ hideProjectFilter = false }: AppliedFilterChipsProps) => {
  const workspaceId = useWorkspaceId();
  const { data: projects } = useGetProjects({ workspaceId });
  const { data: members } = useGetMembers({ workspaceId });
  const { data: workspaceLabels } = useGetLabels({ workspaceId });

  const [{ status, priority, assigneeId, projectId, labels, dueDate, includeArchived }, setFilters] = useTaskFilters();

  const selectedStatuses = status ?? [];
  const selectedPriorities = priority ?? [];
  const selectedAssignees = assigneeId ?? [];
  const selectedLabels = labels ?? [];
  const effectiveProjectId = hideProjectFilter ? null : projectId;

  const hasAnyFilter = Boolean(
    selectedStatuses.length > 0 ||
    selectedPriorities.length > 0 ||
    selectedAssignees.length > 0 ||
    effectiveProjectId ||
    selectedLabels.length > 0 ||
    dueDate ||
    includeArchived,
  );
  if (!hasAnyFilter) return null;

  const selectedProject = effectiveProjectId ? projects?.documents.find((p) => (p.$id || p.id) === effectiveProjectId) : null;

  const labelColorMap: Record<string, string> = {};
  workspaceLabels?.forEach((l) => {
    labelColorMap[l.name] = l.color;
  });

  const handleClearAll = () => {
    setFilters({
      status: null,
      priority: null,
      assigneeId: null,
      projectId: hideProjectFilter ? projectId : null,
      labels: null,
      dueDate: null,
      includeArchived: false,
    });
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5 pt-2">
      {selectedStatuses.map((st) => {
        const meta = STATUS_OPTIONS.find((s) => s.value === st);
        if (!meta) return null;
        return (
          <FilterChip
            key={`status-${st}`}
            label="Trạng thái"
            value={meta.label}
            icon={<meta.icon className={cn('size-3', meta.iconClassName)} />}
            onRemove={() => {
              const next = selectedStatuses.filter((item) => item !== st);
              setFilters({ status: next.length > 0 ? next : null });
            }}
          />
        );
      })}

      {selectedPriorities.map((pr) => {
        const meta = PRIORITY_OPTIONS.find((p) => p.value === pr);
        if (!meta) return null;
        return (
          <FilterChip
            key={`priority-${pr}`}
            label="Ưu tiên"
            value={meta.label}
            icon={<meta.icon className={cn('size-3', meta.iconClassName)} />}
            onRemove={() => {
              const next = selectedPriorities.filter((item) => item !== pr);
              setFilters({ priority: next.length > 0 ? next : null });
            }}
          />
        );
      })}

      {selectedAssignees.map((aId) => {
        const member = members?.documents.find((m) => (m.$id || m.id) === aId);
        return (
          <FilterChip
            key={`assignee-${aId}`}
            label="Người thực hiện"
            value={member?.name || 'Thành viên'}
            icon={
              member ? (
                <MemberAvatar
                  name={member.name}
                  image={member.avatarUrl || member.avatar_url || undefined}
                  className="size-3.5"
                  fallbackClassName="text-[8px]"
                />
              ) : (
                <UserIcon className="size-3 text-neutral-500" />
              )
            }
            onRemove={() => {
              const next = selectedAssignees.filter((item) => item !== aId);
              setFilters({ assigneeId: next.length > 0 ? next : null });
            }}
          />
        );
      })}

      {effectiveProjectId && (
        <FilterChip
          label="Dự án"
          value={selectedProject?.name || 'Dự án'}
          icon={
            selectedProject ? (
              <ProjectAvatar
                name={selectedProject.name}
                image={selectedProject.imageUrl}
                className="size-3.5"
                fallbackClassName="text-[8px]"
              />
            ) : (
              <Folder className="size-3 text-neutral-500" />
            )
          }
          onRemove={() => setFilters({ projectId: null })}
        />
      )}

      {selectedLabels.map((lbl) => (
        <FilterChip
          key={`label-${lbl}`}
          label="Nhãn"
          value={lbl}
          icon={<span className="size-2 rounded-full" style={{ backgroundColor: labelColorMap[lbl] || getDeterministicLabelColor(lbl) }} />}
          onRemove={() => {
            const next = selectedLabels.filter((item) => item !== lbl);
            setFilters({ labels: next.length > 0 ? next : null });
          }}
        />
      ))}

      {dueDate && (
        <FilterChip
          label="Hạn chót"
          value={format(new Date(dueDate), 'dd/MM/yyyy')}
          icon={<CalendarIcon className="size-3 text-neutral-500" />}
          onRemove={() => setFilters({ dueDate: null })}
        />
      )}

      {includeArchived && (
        <FilterChip
          label="Lưu trữ"
          value="Bao gồm đã lưu trữ"
          icon={<Archive className="size-3 text-neutral-500" />}
          onRemove={() => setFilters({ includeArchived: false })}
        />
      )}

      <button
        type="button"
        onClick={handleClearAll}
        className="inline-flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900"
      >
        Xóa tất cả
      </button>
    </div>
  );
};

interface FilterChipProps {
  label: string;
  value: string;
  icon?: React.ReactNode;
  onRemove: () => void;
}

const FilterChip = ({ label, value, icon, onRemove }: FilterChipProps) => (
  <span className="inline-flex items-center gap-1.5 rounded-md border border-neutral-200/90 bg-neutral-50 px-2 py-1 text-xs text-neutral-700">
    <span className="text-muted-foreground">{label}:</span>
    {icon}
    <span className="max-w-[140px] truncate font-medium text-neutral-900">{value}</span>
    <button
      type="button"
      onClick={onRemove}
      title={`Xóa bộ lọc ${label}`}
      className="ml-0.5 cursor-pointer rounded-sm p-0.5 text-neutral-400 transition hover:bg-neutral-200/70 hover:text-neutral-800"
    >
      <X className="size-3" />
    </button>
  </span>
);
