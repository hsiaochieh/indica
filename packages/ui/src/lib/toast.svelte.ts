export type Toast = { id: number; message: string; tone: 'info' | 'error' };

let items = $state<Toast[]>([]);
let next = 1;

export const toasts = {
  get items(): Toast[] {
    return items;
  },
  push(message: string, tone: Toast['tone'] = 'info', ms = 3500): void {
    const id = next++;
    items = [...items, { id, message, tone }];
    setTimeout(() => toasts.dismiss(id), ms);
  },
  dismiss(id: number): void {
    items = items.filter((t) => t.id !== id);
  },
};
