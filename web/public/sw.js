self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("push", (event) => {
  const data = event.data?.json() ?? {};
  event.waitUntil(
    self.registration.showNotification(data.title ?? "Wazo", {
      body: data.body,
      icon: "/icon-192.png",
      badge: "/badge-96.png",
      data: { visit: data.visit },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const visit = event.notification.data?.visit;
  const url = visit ? `/#visit/${visit}` : "/";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(async (windows) => {
      if (!windows.length) return self.clients.openWindow(url);
      await windows[0].navigate(url).catch(() => null);
      return windows[0].focus();
    }),
  );
});
