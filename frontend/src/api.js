const API_ROOT = '/api'

async function request(path, { token, ...options } = {}) {
  const response = await fetch(`${API_ROOT}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })

  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = body.detail
    const message = typeof detail === 'string' ? detail : 'Something went wrong. Please try again.'
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return body
}

function errorFromBody(body, status) {
  const detail = body?.detail
  const error = new Error(typeof detail === 'string' ? detail : 'Something went wrong. Please try again.')
  error.status = status
  return error
}

// Turns one SSE block ("event: delta\ndata: {...}") into { event, data }.
function parseEvent(block) {
  let event = 'message'
  const dataLines = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  return { event, data: dataLines.length ? JSON.parse(dataLines.join('\n')) : null }
}

// POSTs a question and reads the Server-Sent Events reply as it arrives.
// EventSource is not used because it only supports GET and cannot send the Authorization header.
async function streamMessage(token, id, content, { onDelta, signal } = {}) {
  const response = await fetch(`${API_ROOT}/conversations/${id}/messages/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ content }),
    signal,
  })
  if (!response.ok) {
    throw errorFromBody(await response.json().catch(() => ({})), response.status)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    // A network chunk can end in the middle of an event, so keep the unfinished tail in the buffer.
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let boundary
    while ((boundary = buffer.indexOf('\n\n')) !== -1) {
      const { event, data } = parseEvent(buffer.slice(0, boundary))
      buffer = buffer.slice(boundary + 2)
      if (event === 'delta') onDelta?.(data.text)
      else if (event === 'done') return data
      else if (event === 'error') throw errorFromBody(data, 502)
    }
  }
  throw new Error('The reply was cut off. Please try again.')
}

export const api = {
  streamMessage,
  register: (email, password) => request('/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) }),
  login: (email, password) => request('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  me: (token) => request('/auth/me', { token }),
  conversations: (token) => request('/conversations', { token }),
  newConversation: (token) => request('/conversations', { token, method: 'POST' }),
  conversation: (token, id) => request(`/conversations/${id}`, { token }),
  sendMessage: (token, id, content) => request(`/conversations/${id}/messages`, {
    token,
    method: 'POST',
    body: JSON.stringify({ content }),
  }),
}
