// One CDP connection shared by Playwright, which gets it as its transport, and the recorder, which hears every event
// before Playwright does and sends commands of its own.

import WebSocket from 'ws';
import type { ConnectOverCDPTransport } from 'playwright-core';
import type { Kit } from '../../kit.ts';

const OWN = 1_000_000_000; // the ids of commands sent here start past any of Playwright's, which counts from 1

export type CdpEvent = { method: string, params: any, sessionId?: string };

export class Wire {
  readonly heard = new Set<(event: CdpEvent) => void>();
  readonly transport: ConnectOverCDPTransport = {
    send: message => this._socket.send(JSON.stringify(message)),
    close: () => this._socket.close(),
  };
  private _socket: WebSocket;
  private _asked = OWN;
  private _answers = new Map<number, { resolve(result: any): void, reject(error: Error): void }>();

  static async open(kit: Kit): Promise<Wire> {
    const socket = new WebSocket(kit['_endpoint'], { perMessageDeflate: false, maxPayload: 256 * 1024 * 1024,
      allowSynchronousEvents: false }); // or an event right behind an answer is heard before whoever waits for the answer
    kit['_closing'].push(async () => socket.close());
    await new Promise((resolve, reject) => socket.once('open', resolve).once('error', reject));
    return new Wire(socket);
  }

  private constructor(socket: WebSocket) {
    this._socket = socket;
    socket.on('message', data => this._hear(JSON.parse(data.toString())));
    socket.on('close', () => {
      for (const { reject } of this._answers.values())
        reject(new Error('the connection closed'));
      this.transport.onclose?.();
    });
  }

  async call(method: string, params: object = {}, sessionId?: string): Promise<any> {
    if (this._socket.readyState !== WebSocket.OPEN) // ws drops the message and says nothing
      throw new Error('the connection closed');
    const id = ++this._asked;
    return await new Promise((resolve, reject) => {
      this._answers.set(id, { resolve, reject });
      this._socket.send(JSON.stringify({ id, method, params, sessionId }));
    });
  }

  async ping(): Promise<void> {
    await new Promise(resolve => {
      this._socket.once('pong', resolve);
      this._socket.ping();
    });
  }

  private _hear(message: any): void {
    const answer = this._answers.get(message.id);
    if (answer) {
      this._answers.delete(message.id);
      if (message.error)
        answer.reject(new Error(message.error.message));
      else
        answer.resolve(message.result);
      return;
    }
    if (message.method) {
      for (const hear of this.heard)
        hear(message);
    }
    this.transport.onmessage?.(message);
  }
}
