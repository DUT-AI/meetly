'use client';

import { useQuery } from '@tanstack/react-query';

import { taskApi } from './task-api';

interface UseGetTaskActivitiesProps {
  taskId: string;
}

export const useGetTaskActivities = ({ taskId }: UseGetTaskActivitiesProps) => {
  return useQuery({
    queryKey: ['task-activities', taskId],
    queryFn: async () => await taskApi.getTaskActivities(taskId),
    enabled: Boolean(taskId),
  });
};
