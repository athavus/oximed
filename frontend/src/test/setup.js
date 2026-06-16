import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Mock do ResizeObserver que é utilizado pelo Recharts
global.ResizeObserver = vi.fn().mockImplementation(() => ({
  observe: vi.fn(),
  unobserve: vi.fn(),
  disconnect: vi.fn(),
}));
