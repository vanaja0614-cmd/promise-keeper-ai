const EVENT_NAME = "pk:workspace-changed";
const CHANNEL_NAME = "pk:workspace-changed";

let channel: BroadcastChannel | null = null;

function getChannel(): BroadcastChannel | null {
  if (typeof BroadcastChannel === "undefined") return null;
  if (!channel) channel = new BroadcastChannel(CHANNEL_NAME);
  return channel;
}

export function broadcastWorkspaceChange(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(EVENT_NAME));
  }
  getChannel()?.postMessage("changed");
}

export function subscribeWorkspaceChange(handler: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  window.addEventListener(EVENT_NAME, handler);
  const bus = getChannel();
  if (bus) bus.addEventListener("message", handler);
  return () => {
    window.removeEventListener(EVENT_NAME, handler);
    bus?.removeEventListener("message", handler);
  };
}
