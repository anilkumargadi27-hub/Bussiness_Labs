import { useEffect, useRef, useState } from "react";
import { Mic, Video, Square, Download } from "lucide-react";

/** Capture only after a user gesture. No raw media is sent to the API. */
export function Recorder({ camera = false }: { camera?: boolean }) {
  const preview = useRef<HTMLVideoElement>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const active = useRef(true);
  const [state, setState] = useState<"idle" | "waiting" | "recording">("idle");
  const [clip, setClip] = useState<{ url: string; file: string }>();
  const [error, setError] = useState("");
  const [seconds, tick] = useState(0);
  const [consent, agree] = useState(false);
  const limit = camera ? 30 : 3600;
  function stop() {
    const r = recorder.current;
    if (r && r.state !== "inactive") r.stop();
    r?.stream.getTracks().forEach((track) => track.stop());
  }
  useEffect(() => {
    active.current = true;
    function beforeLeave(e: BeforeUnloadEvent) {
      if (recorder.current?.state === "recording") {
        e.preventDefault();
        e.returnValue = true;
      }
    }
    window.addEventListener("beforeunload", beforeLeave);
    return () => {
      active.current = false;
      window.removeEventListener("beforeunload", beforeLeave);
      stop();
    };
  }, []);
  useEffect(
    () => () => {
      if (clip) URL.revokeObjectURL(clip.url);
    },
    [clip],
  );
  useEffect(() => {
    if (state !== "recording") return;
    const start = Date.now();
    const timer = window.setInterval(() => {
      const t = Math.floor((Date.now() - start) / 1000);
      tick(t);
      if (t >= limit) stop();
    }, 250);
    return () => window.clearInterval(timer);
  }, [state, limit]);
  async function start() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError(
        "Recording is unavailable in this browser. Use your device recorder.",
      );
      return;
    }
    setState("waiting");
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: camera,
      });
      if (!active.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const recording = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      const started = new Date();
      recorder.current = recording;
      recording.ondataavailable = (e) => {
        if (e.data.size) chunks.push(e.data);
      };
      recording.onstop = () => {
        recording.stream.getTracks().forEach((t) => t.stop());
        if (!active.current) return;
        setState("idle");
        if (!chunks.length) {
          setError("No recording was captured. Please try again.");
          return;
        }
        const type = chunks[0].type || recording.mimeType;
        const extension = type.includes("mp4")
          ? "mp4"
          : type.includes("ogg")
            ? "ogg"
            : "webm";
        setClip({
          url: URL.createObjectURL(new Blob(chunks, { type })),
          file:
            (camera ? "intro" : "meeting") +
            "-" +
            started.toISOString().replace(/[:.]/g, "-") +
            "." +
            extension,
        });
      };
      recording.onerror = () => {
        setError("Recording interrupted. Check device access.");
        stop();
      };
      recording.start(1000);
      tick(0);
      setState("recording");
      if (preview.current) preview.current.srcObject = stream;
    } catch {
      stream?.getTracks().forEach((t) => t.stop());
      setState("idle");
      setError(
        "Could not start recording. Check permission and device availability.",
      );
    }
  }
  return (
    <div className="stack divider">
      <h3>
        {camera ? <Video /> : <Mic />}
        {camera ? "Camera introduction" : "Meeting audio"}
      </h3>
      <small>
        {camera
          ? "Capture a 30-second camera introduction."
          : "Record a conversation in the room, up to one hour. Use a separate transcript for analysis."}{" "}
        The recording stays on this device. Download it before leaving this
        screen.
      </small>
      {!camera && (
        <label className="row">
          <input
            style={{ width: "auto" }}
            type="checkbox"
            checked={consent}
            disabled={state !== "idle"}
            onChange={(e) => agree(e.target.checked)}
          />
          Everyone has agreed to be recorded.
        </label>
      )}
      {camera && (
        <video
          aria-label="Camera preview"
          hidden={state !== "recording"}
          style={{ maxWidth: "100%", maxHeight: 280 }}
          playsInline
          muted
          autoPlay
          ref={preview}
        />
      )}
      <div className="row wrap">
        {state === "recording" ? (
          <>
            <span role="status">
              Recording · {Math.floor(seconds / 60)}:
              {String(seconds % 60).padStart(2, "0")}
            </span>
            <button className="primary" onClick={stop}>
              <Square /> Stop recording
            </button>
          </>
        ) : (
          <button
            className="outline"
            onClick={start}
            disabled={state === "waiting" || (!camera && !consent) || !!clip}
          >
            {state === "waiting"
              ? "Waiting for permission"
              : camera
                ? "Record introduction"
                : "Record meeting"}
          </button>
        )}
        {clip && (
          <>
            <a href={clip.url} className="outline" download={clip.file}>
              <Download /> Download recording
            </a>
            <button
              onClick={() => {
                if (
                  window.confirm(
                    "Clear this recording from the browser? Download it first to keep a copy.",
                  )
                )
                  setClip(undefined);
              }}
            >
              Clear recording
            </button>
          </>
        )}
      </div>
      {clip &&
        (camera ? (
          <video
            aria-label="Recorded introduction"
            src={clip.url}
            controls
            style={{ maxWidth: "100%", maxHeight: 280 }}
          />
        ) : (
          <audio controls style={{ maxWidth: "100%" }} src={clip.url} />
        ))}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
