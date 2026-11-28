import { beforeEach, expect, test, vi } from 'vitest'
import { apiRequest } from './api'

beforeEach(() => { window.localStorage.clear(); vi.restoreAllMocks() })

test('shows the field and reason from a gateway validation error', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ detail: [{ loc: ['body', 'idea'], msg: 'String should have at most 2000 characters' }] }), { status: 422, headers: { 'Content-Type': 'application/json' } }))
  await expect(apiRequest('/validate', { method: 'POST', body: { idea: 'x' } })).rejects.toMatchObject({ status: 422, message: 'Idea: String should have at most 2000 characters' })
})
