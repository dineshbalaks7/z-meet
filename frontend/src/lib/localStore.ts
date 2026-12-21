import type { LocalMeeting } from "../types/intelligence";
const key = "z-meet-recent-v1";
export function readLocalMeetings(): LocalMeeting[] { try { const value: unknown = JSON.parse(localStorage.getItem(key) || "[]"); return Array.isArray(value) ? value.filter(item => item && typeof item.botId === "string") : []; } catch { return []; } }
export function writeLocalMeetings(value: LocalMeeting[]) { try { localStorage.setItem(key, JSON.stringify(value.slice(0, 200))); } catch { /* Workspace remains usable without storage. */ } }
function database(): Promise<IDBDatabase | null> {
  if (!globalThis.indexedDB) return Promise.resolve(null);
  return new Promise(resolve => { const request = indexedDB.open("z-meet-local-data", 1); request.onupgradeneeded = () => request.result.createObjectStore("transcripts"); request.onerror = () => resolve(null); request.onsuccess = () => resolve(request.result); });
}
export async function cacheTranscript(botId: string, data: unknown): Promise<void> { const db = await database(); if (!db) return; await new Promise<void>(resolve => { const tx = db.transaction("transcripts", "readwrite"); tx.objectStore("transcripts").put(data, botId); tx.oncomplete = tx.onerror = tx.onabort = () => resolve(); }); db.close(); }
export async function readTranscript(botId: string): Promise<unknown> { const db = await database(); if (!db) return null; const value = await new Promise(resolve => { const request = db.transaction("transcripts").objectStore("transcripts").get(botId); request.onsuccess = () => resolve(request.result); request.onerror = () => resolve(null); }); db.close(); return value; }
