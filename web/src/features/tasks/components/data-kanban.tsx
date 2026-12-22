'use client';

import { DragDropContext, Draggable, type DropResult, Droppable } from '@hello-pangea/dnd';
import { PanelLeftOpen } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';

import { Button } from '@/components/ui/button';
import { TaskQuickAdd } from '@/features/tasks/components/task-quick-add';
import { type TaskDisplayProperties } from '@/features/tasks/hooks/use-task-display-properties';
import { type PopulatedTask, TaskStatus } from '@/features/tasks/types';
import { cn, snakeCaseToTitleCase } from '@/lib/utils';

import { KanbanCard } from './kanban-card';
import { KanbanColumnHeader, statusIconMap } from './kanban-column-header';

const boards: TaskStatus[] = [TaskStatus.BACKLOG, TaskStatus.TODO, TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW, TaskStatus.DONE];

const COLLAPSED_STORAGE_KEY = 'meetly:kanban-collapsed-columns';

type TasksState = {
  [key in TaskStatus]: PopulatedTask[];
};

interface DataKanbanProps {
  data: PopulatedTask[];
  onChange: (tasks: { $id: string; status: TaskStatus; position: number }[]) => void;
  workspaceId?: string;
  projectId?: string | null;
  displayProperties?: TaskDisplayProperties;
  hideProjectBadge?: boolean;
}

export const DataKanban = ({ data, onChange, workspaceId, projectId, displayProperties, hideProjectBadge }: DataKanbanProps) => {
  const [collapsedColumns, setCollapsedColumns] = useState<Record<string, boolean>>(() => {
    if (typeof window === 'undefined') return {};
    try {
      const raw = window.localStorage.getItem(COLLAPSED_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
    } catch {
      return {};
    }
  });

  const toggleCollapseColumn = useCallback((board: TaskStatus) => {
    setCollapsedColumns((prev) => {
      const next = { ...prev, [board]: !prev[board] };
      try {
        window.localStorage.setItem(COLLAPSED_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage errors
      }
      return next;
    });
  }, []);

  const [tasks, setTasks] = useState<TasksState>(() => {
    const initialTasks: TasksState = {
      [TaskStatus.BACKLOG]: [],
      [TaskStatus.TODO]: [],
      [TaskStatus.IN_PROGRESS]: [],
      [TaskStatus.IN_REVIEW]: [],
      [TaskStatus.DONE]: [],
    };

    data.forEach((task) => {
      initialTasks[task.status].push(task);
    });

    Object.keys(initialTasks).forEach((status) => {
      initialTasks[status as TaskStatus].sort((a, b) => a.position - b.position);
    });

    return initialTasks;
  });

  useEffect(() => {
    const newTasks: TasksState = {
      [TaskStatus.BACKLOG]: [],
      [TaskStatus.TODO]: [],
      [TaskStatus.IN_PROGRESS]: [],
      [TaskStatus.IN_REVIEW]: [],
      [TaskStatus.DONE]: [],
    };

    data.forEach((task) => {
      newTasks[task.status].push(task);
    });

    Object.keys(newTasks).forEach((status) => {
      newTasks[status as TaskStatus].sort((a, b) => a.position - b.position);
    });

    setTasks(newTasks);
  }, [data]);

  const onDragEnd = useCallback(
    (result: DropResult) => {
      if (!result.destination) return;

      const { source, destination } = result;
      const sourceStatus = source.droppableId as TaskStatus;
      const destStatus = destination.droppableId as TaskStatus;

      let updatesPayload: { $id: string; status: TaskStatus; position: number }[] = [];

      setTasks((prevTasks) => {
        const newTasks = { ...prevTasks };

        // Safely remove the task from the source column
        const sourceColumn = [...newTasks[sourceStatus]];
        const [movedTask] = sourceColumn.splice(source.index, 1);

        // If there is no moved task, return the previous state
        if (!movedTask) {
          console.error('No task found at the source index.');
          return prevTasks;
        }

        // Create a new task object with updated status
        const updatedMovedTask = sourceStatus !== destStatus ? { ...movedTask, status: destStatus } : movedTask;

        // Update the source column
        newTasks[sourceStatus] = sourceColumn;

        // Add the task to the destination column
        const destColumn = [...newTasks[destStatus]];
        destColumn.splice(destination.index, 0, updatedMovedTask);
        newTasks[destStatus] = destColumn;

        // Prepare minimal update payloads
        updatesPayload = [];

        updatesPayload.push({
          $id: updatedMovedTask.$id,
          status: destStatus,
          position: Math.min((destination.index + 1) * 1000, 1_000_000),
        });

        // Update affected tasks positions in the destination column
        newTasks[destStatus].forEach((task, index) => {
          if (task && task.$id !== updatedMovedTask.$id) {
            const newPosition = Math.min((index + 1) * 1000, 1_000_000);

            if (task.position !== newPosition) {
              updatesPayload.push({
                $id: task.$id,
                status: destStatus,
                position: newPosition,
              });
            }
          }
        });

        // If the task moved between columns, update positions in the source column
        if (sourceStatus !== destStatus) {
          newTasks[sourceStatus].forEach((task, index) => {
            const newPosition = Math.min((index + 1) * 1000, 1_000_000);

            if (task.position !== newPosition) {
              updatesPayload.push({
                $id: task.$id,
                status: sourceStatus,
                position: newPosition,
              });
            }
          });
        }

        return newTasks;
      });

      onChange(updatesPayload);
    },
    [onChange],
  );

  return (
    <DragDropContext onDragEnd={onDragEnd}>
      <div className="custom-scrollbar flex items-start gap-x-3 overflow-x-auto pb-4">
        {boards.map((board) => {
          const isCollapsed = Boolean(collapsedColumns[board]);
          const columnTasks = tasks[board];

          return (
            <div
              key={board}
              className={cn(
                'rounded-xl border border-neutral-200/60 bg-neutral-100/80 transition-all',
                isCollapsed ? 'flex w-12 shrink-0 flex-col items-center py-2' : 'min-w-[275px] flex-1 p-2',
              )}
            >
              {isCollapsed ? (
                <Droppable droppableId={board}>
                  {(provided, snapshot) => (
                    <div
                      {...provided.droppableProps}
                      ref={provided.innerRef}
                      className={cn(
                        'flex min-h-[260px] w-full flex-col items-center gap-3 rounded-lg px-1 py-1 transition-colors',
                        snapshot.isDraggingOver && 'bg-blue-50/80 ring-1 ring-blue-300',
                      )}
                    >
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="size-7 text-neutral-500 hover:bg-white hover:text-neutral-900"
                        title={`Mở rộng cột ${snakeCaseToTitleCase(board)}`}
                        onClick={() => toggleCollapseColumn(board)}
                      >
                        <PanelLeftOpen className="size-4" />
                      </Button>

                      <div className="shrink-0">{statusIconMap[board]}</div>

                      <div className="flex size-5 items-center justify-center rounded-md bg-neutral-200 text-xs font-semibold text-neutral-700">
                        {columnTasks.length}
                      </div>

                      <button
                        type="button"
                        onClick={() => toggleCollapseColumn(board)}
                        className="cursor-pointer select-none py-1 text-xs font-semibold tracking-wide text-neutral-600 transition hover:text-neutral-900 [writing-mode:vertical-rl]"
                      >
                        {snakeCaseToTitleCase(board)}
                      </button>

                      <div className="hidden">{provided.placeholder}</div>
                    </div>
                  )}
                </Droppable>
              ) : (
                <>
                  <KanbanColumnHeader board={board} taskCount={columnTasks.length} onToggleCollapse={() => toggleCollapseColumn(board)} />

                  <Droppable droppableId={board}>
                    {(provided, snapshot) => (
                      <div
                        {...provided.droppableProps}
                        ref={provided.innerRef}
                        className={cn('min-h-[200px] rounded-lg py-1.5 transition-colors', snapshot.isDraggingOver && 'bg-blue-50/50')}
                      >
                        {columnTasks.map((task, index) => (
                          <Draggable key={task.$id} draggableId={task.$id} index={index}>
                            {(provided) => (
                              <div {...provided.draggableProps} {...provided.dragHandleProps} ref={provided.innerRef}>
                                <KanbanCard task={task} displayProperties={displayProperties} hideProjectBadge={hideProjectBadge} />
                              </div>
                            )}
                          </Draggable>
                        ))}

                        {provided.placeholder}
                      </div>
                    )}
                  </Droppable>

                  {workspaceId && <TaskQuickAdd status={board} workspaceId={workspaceId} projectId={projectId} variant="kanban" />}
                </>
              )}
            </div>
          );
        })}
      </div>
    </DragDropContext>
  );
};
