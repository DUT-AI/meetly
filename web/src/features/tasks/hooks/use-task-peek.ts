import { parseAsString, useQueryState } from 'nuqs';

export const useTaskPeek = () => {
  const [taskId, setTaskId] = useQueryState('peek-task', parseAsString);

  const open = (id: string) => setTaskId(id);
  const close = () => setTaskId(null);

  return {
    taskId,
    setTaskId,
    open,
    close,
  };
};
