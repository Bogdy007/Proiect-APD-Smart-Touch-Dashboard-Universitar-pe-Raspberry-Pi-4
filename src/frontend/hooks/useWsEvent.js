import { useEffect, useRef } from "react";
import { subscribe } from "../realtime/socket";

export default function useWsEvent(type, handler) {
 const handlerRef = useRef(handler);

 useEffect(() => {
  handlerRef.current = handler;
 }, [handler]);

 useEffect(
  () => subscribe(type, (payload) => handlerRef.current(payload)),
  [type],
 );
}
