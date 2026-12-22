import { addMonths, format, getDay, parse, startOfWeek, subMonths } from 'date-fns';
import { enUS } from 'date-fns/locale';
import { CalendarIcon, ChevronLeft, ChevronRight } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Calendar, dateFnsLocalizer } from 'react-big-calendar';
import 'react-big-calendar/lib/css/react-big-calendar.css';

import { Button } from '@/components/ui/button';
import type { PopulatedTask } from '@/features/tasks/types';

import './data-calendar.css';
import { EventCard } from './event-card';

const locales = {
  'en-US': enUS,
};

const localizer = dateFnsLocalizer({
  format,
  parse,
  startOfWeek,
  getDay,
  locales,
});

interface DataCalendarProps {
  data: PopulatedTask[];
}

interface CustomToolbarProps {
  date: Date;
  onNavigate: (action: 'PREV' | 'NEXT' | 'TODAY') => void;
}

const CustomToolbar = ({ date, onNavigate }: CustomToolbarProps) => {
  return (
    <div className="mb-4 flex w-full items-center justify-center gap-x-2 lg:w-auto lg:justify-start">
      <Button title="Previous Month" onClick={() => onNavigate('PREV')} variant="secondary" size="icon">
        <ChevronLeft className="size-4" />
      </Button>

      <div className="flex h-8 w-full items-center justify-center rounded-md border border-input px-3 py-2 lg:w-auto">
        <CalendarIcon className="mr-2 size-4" />
        <p className="text-sm">{format(date, 'MMMM yyyy')}</p>
      </div>

      <Button title="Next Month" onClick={() => onNavigate('NEXT')} variant="secondary" size="icon">
        <ChevronRight className="size-4" />
      </Button>
    </div>
  );
};

export const DataCalendar = ({ data }: DataCalendarProps) => {
  const initialDate = useMemo(() => {
    const firstDated = data.find((t) => t.startDate || t.dueDate);
    if (!firstDated) return new Date();
    const raw = firstDated.startDate || firstDated.dueDate;
    const parsed = raw ? new Date(raw) : new Date();
    return Number.isNaN(parsed.getTime()) ? new Date() : parsed;
  }, [data]);

  const [value, setValue] = useState(initialDate);

  const events = useMemo(() => {
    return data
      .filter((task) => Boolean(task.startDate || task.dueDate))
      .map((task) => {
        const rawStart = task.startDate || task.dueDate;
        const rawEnd = task.dueDate || task.startDate || rawStart;
        const start = new Date(rawStart);
        let end = new Date(rawEnd);
        if (end < start) {
          end = start;
        }
        const labelPrefix = task.identifier ? `[${task.identifier}] ` : '';
        return {
          start,
          end,
          title: `${labelPrefix}${task.name}`,
          project: task.project,
          assignees: task.assignees,
          status: task.status,
          id: task.$id,
        };
      });
  }, [data]);

  const handleNavigate = (action: 'PREV' | 'NEXT' | 'TODAY') => {
    if (action === 'PREV') setValue(subMonths(value, 1));
    else if (action === 'NEXT') setValue(addMonths(value, 1));
    else if (action === 'TODAY') setValue(new Date());
  };

  return (
    <Calendar
      localizer={localizer}
      date={value}
      events={events}
      views={['month']}
      defaultView="month"
      toolbar
      showAllEvents
      className="h-full"
      max={new Date(new Date().setFullYear(new Date().getFullYear() + 1))}
      formats={{
        weekdayFormat: (date, culture, localizer) => localizer?.format(date, 'EEE', culture) ?? '',
      }}
      components={{
        eventWrapper: ({ event }) => (
          <EventCard id={event.id} title={event.title} assignees={event.assignees} project={event.project} status={event.status} />
        ),
        toolbar: () => <CustomToolbar date={value} onNavigate={handleNavigate} />,
      }}
    />
  );
};
