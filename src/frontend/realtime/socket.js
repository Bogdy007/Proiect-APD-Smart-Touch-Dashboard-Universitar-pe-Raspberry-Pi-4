const MIN_DELAY_MS = 1000;
const MAX_DELAY_MS = 30000;

const listeners = new Map();
let started = false;
let attempts = 0;
let timer = null;

function wsUrl() {
 const protocol = window.location.protocol === "https:" ? "wss" : "ws";
 return `${protocol}://${window.location.host}/ws`;
}

function emit(type, payload) {
 listeners.get(type)?.forEach((handler) => {
  try {
   handler(payload);
  } catch (err) {
   console.error(`WebSocket handler for "${type}" failed`, err);
  }
 });
}

function scheduleReconnect() {
 if (timer) return;
 const delay = Math.min(MIN_DELAY_MS * 2 ** attempts, MAX_DELAY_MS);
 attempts += 1;
 timer = setTimeout(() => {
  timer = null;
  connect();
 }, delay);
}

function connect() {
 const ws = new WebSocket(wsUrl());

 ws.onopen = () => {
  attempts = 0;
  emit("ws:open");
 };

 ws.onmessage = (event) => {
  let message;
  try {
   message = JSON.parse(event.data);
  } catch {
   return;
  }
  if (message?.type) emit(message.type, message.payload);
 };

 ws.onclose = () => {
  emit("ws:close");
  scheduleReconnect();
 };

 ws.onerror = () => ws.close();
}

export function subscribe(type, handler) {
 if (!started) {
  started = true;
  connect();
 }
 let set = listeners.get(type);
 if (!set) {
  set = new Set();
  listeners.set(type, set);
 }
 set.add(handler);
 return () => set.delete(handler);
}
