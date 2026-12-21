import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import type { PropsWithChildren } from "react";
import { listIndexedMeetings } from "../services/zmeet";
import { readLocalMeetings, writeLocalMeetings } from "../lib/localStore";
import { getApiErrorMessage } from "../lib/api";
import type { LocalMeeting } from "../types/intelligence";

interface WorkspaceState {
  meetings: LocalMeeting[];
  loading: boolean;
  error: string | null;
  refresh: () => void;
  saveMeeting: (meeting: Partial<LocalMeeting> & { botId: string }) => void;
}

const Context = createContext<WorkspaceState | null>(null);

export function WorkspaceProvider({ children }: PropsWithChildren) {
  const [meetings, setMeetings] = useState<LocalMeeting[]>(readLocalMeetings);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(false);

  const saveMeeting = useCallback(
    (patch: Partial<LocalMeeting> & { botId: string }) =>
      setMeetings(previous => {
        const old = previous.find(item => item.botId === patch.botId);
        const record: LocalMeeting = {
          title: null,
          platform: null,
          meetingDate: null,
          language: null,
          duration: null,
          addedAt: new Date().toISOString(),
          ...old,
          ...patch,
        };
        const value = [
          record,
          ...previous.filter(item => item.botId !== patch.botId),
        ];
        writeLocalMeetings(value);
        return value;
      }),
    []
  );

  const fetchMeetings = useCallback(() => {
    void listIndexedMeetings(true)
      .then(indexed => {
        if (!alive.current) return;
        setError(null);
        setMeetings(previous => {
          const indexedIds = new Set(indexed.map(item => item.metadata.bot_id));
          const records = new Map(
            previous.map(item => [
              item.botId,
              indexedIds.has(item.botId) ? item : { ...item, indexed: false },
            ])
          );
          for (const { metadata: m } of indexed) {
            const old = records.get(m.bot_id);
            records.set(m.bot_id, {
              title: null,
              botId: m.bot_id,
              platform: old?.platform || null,
              meetingDate: null,
              language: null,
              duration: old?.duration ?? null,
              addedAt: old?.addedAt || "",
              ...old,
              indexed: true,
              ...(m.project_id ? { projectId: m.project_id } : {}),
              ...(m.meeting_title ? { title: m.meeting_title } : {}),
              ...(m.meeting_date ? { meetingDate: m.meeting_date } : {}),
              ...(m.duration_seconds != null ? { duration: m.duration_seconds } : {}),
              ...(m.started_at ? { startedAt: m.started_at } : {}),
              ...(m.meeting_timezone ? { meetingTimezone: m.meeting_timezone } : {}),
              ...(m.language ? { language: m.language } : {}),
            });
          }
          const value = [...records.values()];
          writeLocalMeetings(value);
          return value;
        });
      })
      .catch((reason: unknown) => {
        if (alive.current) setError(getApiErrorMessage(reason));
      })
      .finally(() => {
        if (alive.current) setLoading(false);
      });
  }, []);

  const refresh = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchMeetings();
  }, [fetchMeetings]);

  useEffect(() => {
    alive.current = true;
    fetchMeetings();
    return () => {
      alive.current = false;
    };
  }, [fetchMeetings]);

  return (
    <Context.Provider value={{ meetings, loading, error, refresh, saveMeeting }}>
      {children}
    </Context.Provider>
  );
}

export function useWorkspace() {
  const value = useContext(Context);
  if (!value) throw new Error("WorkspaceProvider is required");
  return value;
}
