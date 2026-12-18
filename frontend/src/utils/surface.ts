/**
 * Reading pages are the ones the Aurora layer styles; admin and login draw
 * their own chrome. Kept in one place so the pre-mount paint in `main.ts` and
 * the route watcher in `App.vue` cannot drift apart.
 */
export function isReadingPath(path: string): boolean {
  return path !== '/login' && !path.startsWith('/admin')
}
