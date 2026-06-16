import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import App from './App';

// Mock global.fetch
const mockFetch = vi.fn();
global.fetch = mockFetch;

// Mock global.WebSocket
class MockWebSocket {
  constructor(url) {
    this.url = url;
    setTimeout(() => {
      if (this.onopen) this.onopen();
    }, 0);
  }
  close() {}
  send() {}
}
global.WebSocket = MockWebSocket;

// Mock ResponsiveContainer from Recharts since SVG dimensions are 0 in JSDOM
vi.mock('recharts', async () => {
  const original = await vi.importActual('recharts');
  return {
    ...original,
    ResponsiveContainer: ({ children }) => (
      <div style={{ width: '100%', height: '100%' }}>{children}</div>
    ),
  };
});

describe('App Dashboard Component', () => {
  beforeEach(() => {
    mockFetch.mockReset();
    
    // Default mock responses
    mockFetch.mockImplementation((url) => {
      if (url.includes('/api/config')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            telegram_token: '123:abc',
            chat_id: '8468174419',
            spo2_min: 92,
            bpm_min: 50,
            bpm_max: 120,
            cooldown_seconds: 300,
          }),
        });
      }
      if (url.includes('/api/leituras')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            leituras: [
              {
                spo2: 95.0,
                bpm: 72.0,
                timestamp: '2026-06-16T12:00:00Z',
              }
            ],
          }),
        });
      }
      if (url.includes('/api/status')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            ble_conectado: true,
            mensagem: 'Oxímetro Conectado',
          }),
        });
      }
      return Promise.reject(new Error('Unknown url: ' + url));
    });
  });

  it('renders dashboard title and main sections', async () => {
    render(<App />);
    
    // Wait for the async loaded configs to populate inputs to avoid act warnings
    const chatInput = await screen.findByPlaceholderText('ID do chat para envio');
    expect(chatInput).toBeInTheDocument();
    
    // Header title
    expect(screen.getByText('Monitor de Saúde BLE')).toBeInTheDocument();
    
    // Cards titles
    expect(screen.getByText('Saturação de Oxigênio (SpO2)')).toBeInTheDocument();
    expect(screen.getByText('Frequência Cardíaca (BPM)')).toBeInTheDocument();
    
    // Settings title
    expect(screen.getByText('Configurações de Alerta')).toBeInTheDocument();
  });

  it('updates form fields and saves config', async () => {
    render(<App />);
    
    // Wait for data load
    const chatInput = await screen.findByPlaceholderText('ID do chat para envio');
    expect(chatInput.value).toBe('8468174419');
    
    // Change ID
    fireEvent.change(chatInput, { target: { value: '99999999' } });
    expect(chatInput.value).toBe('99999999');
    
    // Click submit
    mockFetch.mockImplementationOnce((url, options) => {
      expect(url).toBe('/api/config');
      expect(options.method).toBe('PUT');
      return Promise.resolve({ ok: true });
    });
    
    const saveButton = screen.getByRole('button', { name: /Salvar Configurações/ });
    fireEvent.click(saveButton);
    
    await waitFor(() => {
      expect(screen.getByDisplayValue('99999999')).toBeInTheDocument();
    });
  });
});
