/** Typed request/response shapes. Field names are already the wire (camelCase) format. */

export interface NotificationInput {
  /** Required. Bold heading of the notification. */
  title: string;
  body?: string;
  /** Opened when the notification body is clicked. */
  url?: string;
  /** Large icon (typically 192×192). */
  icon?: string;
  /** Monochrome status-bar badge (raster PNG). */
  badge?: string;
  /** Hero image (Chrome/Android). */
  image?: string;
  /** Collapse key — a newer notification with the same tag replaces the old. */
  tag?: string;
  /** Up to two action buttons: `[{ action, title, icon? }]`. */
  actions?: Array<Record<string, unknown>>;
  /** Per-action click targets, `{ action: url }`. Falls back to `url`. */
  actionUrls?: Record<string, string>;
  /** App-icon badge number on installed PWAs; 0 clears it. */
  badgeCount?: number;
}

export interface SendResult {
  /** Immediate send: number delivered. */
  sent?: number;
  /** Immediate send: stale subscriptions pruned (410/404). */
  removed?: number;
  /** Immediate send: transient failures. */
  failed?: number;
  /** True when the send was deferred to the worker (scheduled). */
  scheduled: boolean;
  /** The raw JSON body returned by the API. */
  raw: Record<string, unknown>;
}
