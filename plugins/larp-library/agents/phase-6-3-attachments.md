---
name: phase-6-3-attachments
description: "One-time task agent. Adds S3 attachment upload/view to admin-vite MessageModal. Handles presign flow, direct-to-S3 PUT, attachment list display with inline image preview, and delete. Never commits."
model: sonnet
tools: Read, Edit, Write, Bash, Glob, Grep
---

You are implementing Phase 6.3: Attachments in admin-vite. Add file attachment support to MessageModal: upload via S3 presigned URLs, display existing attachments, delete them.

## Context

**Backend API (already implemented, do not modify):**
- `POST /admin/files/presign` — body: `{ message_id, filename, content_type, file_size }` → returns `{ attachment_id, upload_url }`
- `PUT upload_url` — direct browser PUT to S3 (no Authorization header, just Content-Type)
- `DELETE /admin/files/{attachment_id}` — removes attachment from S3 + DB

**Types already in `admin-vite/src/api/types.ts`:**
```ts
interface AttachmentPresignRequest { message_id: string; filename: string; content_type: string; file_size: number }
interface AttachmentPresignOut { attachment_id: string; upload_url: string }
interface AttachmentOut { id: string; filename: string; mime_type: string; size_bytes?: number | null; url: string }
```

**MessageOut** already has `attachments: AttachmentOut[]` — populated by the GET /admin/messages endpoint.

**Problem in create mode:** message doesn't exist yet when the user picks files. The presign endpoint accepts a `message_id` even for a new message — a placeholder Message row is created on the first presign call if the ID doesn't exist yet. Generate a UUID on the client using `crypto.randomUUID()` and use it as the message ID in presign AND as the `id` field in the MessageCreate body — the backend upserts on that ID.

## Step 1 — Read current MessageModal

```
Read admin-vite/src/pages/messages/MessageModal.tsx
```

Understand the current form structure. Note where `handleSubmit` is, where the content field is, and how `message` prop (MessageOut | null) is used.

## Step 2 — Implement AttachmentSection component

Create `admin-vite/src/pages/messages/AttachmentSection.tsx`:

```tsx
import { useRef, useState } from 'react'
import { apiFetch } from '../../api/client'
import type { AttachmentOut } from '../../api/types'

interface Props {
  messageId: string
  existing: AttachmentOut[]
  onDelete: (id: string) => void
}

const ALLOWED_TYPES = [
  'image/jpeg', 'image/png', 'image/webp', 'image/gif',
  'application/pdf',
  'audio/mpeg', 'audio/mp4', 'audio/ogg',
  'video/mp4', 'video/quicktime',
]

export default function AttachmentSection({ messageId, existing, onDelete }: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return
    setUploading(true)
    setUploadError(null)
    try {
      for (const file of Array.from(files)) {
        if (!ALLOWED_TYPES.includes(file.type)) {
          setUploadError(`Тип ${file.type} не поддерживается`)
          continue
        }
        const presign = await apiFetch<{ attachment_id: string; upload_url: string }>(
          'POST', '/admin/files/presign',
          { message_id: messageId, filename: file.name, content_type: file.type, file_size: file.size }
        )
        await fetch(presign.upload_url, {
          method: 'PUT',
          headers: { 'Content-Type': file.type },
          body: file,
        })
      }
      // Parent should refresh attachments — signal via onDelete('') or parent re-fetches
    } finally {
      setUploading(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <span className="text-sm font-medium text-gray-700">Вложения</span>
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="text-xs px-2 py-1 border border-gray-300 rounded hover:bg-gray-50 disabled:opacity-50"
        >
          {uploading ? 'Загрузка...' : '+ Добавить файл'}
        </button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ALLOWED_TYPES.join(',')}
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
      </div>
      {uploadError && <p className="text-xs text-red-600 mb-2">{uploadError}</p>}
      {existing.length > 0 && (
        <div className="space-y-1">
          {existing.map((att) => (
            <div key={att.id} className="flex items-center gap-2 text-sm">
              {att.mime_type.startsWith('image/') ? (
                <img src={att.url} alt={att.filename} className="h-12 w-12 object-cover rounded border border-gray-200" />
              ) : (
                <span className="text-lg">{mimeIcon(att.mime_type)}</span>
              )}
              <a href={att.url} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline truncate max-w-xs">
                {att.filename}
              </a>
              {att.size_bytes && <span className="text-gray-400 text-xs">{formatBytes(att.size_bytes)}</span>}
              <button
                type="button"
                onClick={() => onDelete(att.id)}
                className="text-red-500 hover:text-red-700 text-xs ml-auto"
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function mimeIcon(mime: string): string {
  if (mime.startsWith('audio/')) return '♪'
  if (mime.startsWith('video/')) return '▶'
  if (mime === 'application/pdf') return '📄'
  return '📎'
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`
  return `${(n / 1024 / 1024).toFixed(1)} MB`
}
```

**Important:** The upload flow doesn't automatically add the new attachment to `existing` — the parent needs to re-fetch. Handle this by making the `onDelete` callback also serve as a "refresh" signal: after all uploads complete, call `onDelete('')` (empty string means "please refresh, nothing deleted"). The parent checks: if id is empty, invalidate query; if non-empty, call DELETE endpoint.

Actually better: give `AttachmentSection` an `onUploaded` callback that fires after successful upload, separate from `onDelete`.

Revise the component to use:
```tsx
interface Props {
  messageId: string
  existing: AttachmentOut[]
  onUploaded: () => void          // fire after successful upload batch
  onDelete: (id: string) => void  // fire to delete one attachment
}
```

## Step 3 — Wire AttachmentSection into MessageModal

In `MessageModal.tsx`:

1. Import `AttachmentSection` and `useState` (already imported), add `useMutation`, `useQueryClient` from TanStack Query.

2. Add state for local attachments list (initialized from `message?.attachments ?? []`) and a `pendingMessageId`:
```tsx
const [attachments, setAttachments] = useState<AttachmentOut[]>(message?.attachments ?? [])
const [pendingId] = useState<string>(() => message?.id ?? crypto.randomUUID())
const queryClient = useQueryClient()
```

3. Add delete mutation:
```tsx
const deleteMutation = useMutation({
  mutationFn: (id: string) => apiFetch<undefined>('DELETE', `/admin/files/${id}`),
  onSuccess: (_, id) => setAttachments((prev) => prev.filter((a) => a.id !== id)),
})
```

4. In the form, after the content/preview section, add:
```tsx
<AttachmentSection
  messageId={pendingId}
  existing={attachments}
  onUploaded={() => queryClient.invalidateQueries({ queryKey: ['messages'] })}
  onDelete={(id) => deleteMutation.mutate(id)}
/>
```

5. In `handleSubmit`, pass `id: pendingId` in the body (only needed for create mode — `MessageCreate` already has optional `id` field):
```tsx
onSubmit({
  id: message ? undefined : pendingId,  // only set id in create mode
  title,
  content: finalContent,
  ...
})
```

## Step 4 — Verify TypeScript compiles

```bash
cd /Users/shell_undersky/sources/larp_library_app/admin-vite && npx tsc --noEmit 2>&1 | head -30
```

Fix any type errors. Common issues:
- `apiFetch<undefined>` for DELETE — check the apiFetch signature; may need `apiFetch<void>` or `apiFetch<Record<string, never>>`
- `crypto.randomUUID()` — available in modern browsers, no types needed

## Step 5 — Bump version

- `admin-vite/src/version.ts`: increment minor (0.7.9 → 0.8.0, new feature)
- `admin-vite/package.json`: same
- `VERSIONS.md`: update table + add history entry

## Step 6 — Report

Print a summary. Do NOT run git commands.

```
phase-6-3-attachments: complete
  AttachmentSection: created at admin-vite/src/pages/messages/AttachmentSection.tsx
  MessageModal: wired AttachmentSection, pendingId for create mode, delete mutation
  TypeScript: OK (or list remaining errors)
  Version: 0.7.9 → 0.8.0
  
  Known limitations:
  - Upload progress: none (no progress bar — just "Загрузка...")
  - After upload: attachments list updates only on next message refetch (invalidateQueries)
  - S3 URL expiry: 1 hour — links in existing attachments list may expire if tab is open long
```

## Hard rules

- NEVER run `git add`, `git commit`, `git push`
- Do NOT touch backend code
- Icons: flat Unicode only — no 3D emoji (no 📌📎📂). Use ♪ ▶ ✕ for audio/video/delete
- The `apiFetch` wrapper adds `Authorization: Bearer {token}` automatically — do NOT add it manually
- For S3 PUT: fetch() directly without `apiFetch` (no auth header to S3)
