/**
 * AdminInvitePage — admin invite-user form.
 *
 * ⚠ FRESH FOR THE MODULE (not extracted from OSM source).
 * OSM's `AdminTeamPage.tsx` is a team-tracking page (setup progress,
 * admin overrides, voicemail config) — it does NOT include an invite
 * UI. The invite endpoint exists in OSM's `auth/router.py` but no
 * dedicated React form was built. This component is the reference UI
 * for the endpoint.
 *
 * API CONTRACT:
 *   POST /api/auth/admin/users
 *     body: { email, full_name?, role?, send_invite }
 *     response (201): { data: {
 *       user_id, email, invite_link, email_send_attempted, email_sent
 *     } }
 *
 * RULE 11: invite_link is ALWAYS in the response, regardless of
 * email_sent status. The UI surfaces it as a manual-fallback when the
 * email send failed (or when the admin wants to share via another
 * channel).
 *
 * IMPORT ASSUMPTIONS:
 *   @/api/client       → HTTP client
 *   @tanstack/react-query, lucide-react, sonner
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Copy, Check, AlertTriangle } from 'lucide-react'
import { api } from '@/api/client'

interface InviteResponse {
  user_id: string
  email: string
  invite_link: string
  email_send_attempted: boolean
  email_sent: boolean
}

export default function AdminInvitePage() {
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [sendInvite, setSendInvite] = useState(true)
  const [result, setResult] = useState<InviteResponse | null>(null)
  const [copied, setCopied] = useState(false)

  const inviteMut = useMutation({
    mutationFn: async (body: {
      email: string
      full_name: string | null
      send_invite: boolean
    }) => {
      const resp = await api.post<{ data: InviteResponse }>(
        '/auth/admin/users',
        body,
      )
      return resp.data
    },
    onSuccess: (data) => {
      setResult(data)
      setEmail('')
      setFullName('')
      if (data.email_send_attempted && data.email_sent) {
        toast.success(`Invite email sent to ${data.email}`)
      } else if (data.email_send_attempted && !data.email_sent) {
        toast.error('Invite email failed — share the link manually')
      } else {
        toast.success(`User created. Share the invite link manually.`)
      }
    },
    onError: (e: any) => toast.error(`Invite failed: ${e.message || ''}`),
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!email) return
    setResult(null)
    setCopied(false)
    inviteMut.mutate({
      email,
      full_name: fullName || null,
      send_invite: sendInvite,
    })
  }

  const handleCopy = async () => {
    if (!result?.invite_link) return
    await navigator.clipboard.writeText(result.invite_link)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="max-w-2xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
          Invite team member
        </h1>
        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
          Create a new user account and optionally email them an invite link.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-4 bg-white dark:bg-gray-900 border rounded-lg p-5"
      >
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
            Email
          </label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="newmember@example.com"
            className="w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
            Full name (optional)
          </label>
          <input
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Jane Smith"
            className="w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={sendInvite}
            onChange={(e) => setSendInvite(e.target.checked)}
          />
          Send invite email
        </label>
        <button
          type="submit"
          disabled={inviteMut.isPending || !email}
          className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
        >
          {inviteMut.isPending ? 'Creating…' : 'Create user'}
        </button>
      </form>

      {result && (
        <div className="bg-white dark:bg-gray-900 border rounded-lg p-5 space-y-3">
          <div className="flex items-start gap-3">
            <Check className="h-5 w-5 text-green-500 mt-0.5" />
            <div className="flex-1">
              <p className="font-medium text-gray-900 dark:text-gray-100">
                User created
              </p>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                {result.email}
              </p>
            </div>
          </div>

          {result.email_send_attempted && !result.email_sent && (
            <div className="flex items-start gap-3 p-3 bg-amber-50 dark:bg-amber-900/30 border border-amber-200 rounded-md">
              <AlertTriangle className="h-4 w-4 text-amber-600 mt-0.5 shrink-0" />
              <p className="text-sm text-amber-800 dark:text-amber-300">
                Invite email failed to send. Share the link below manually.
              </p>
            </div>
          )}

          {result.email_send_attempted && result.email_sent && (
            <div className="flex items-start gap-3 p-3 bg-green-50 dark:bg-green-900/30 border border-green-200 rounded-md">
              <Check className="h-4 w-4 text-green-600 mt-0.5 shrink-0" />
              <p className="text-sm text-green-800 dark:text-green-300">
                Invite email sent. Link below is the manual fallback (Rule 11).
              </p>
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
              Invite link
            </label>
            <div className="flex items-center gap-2">
              <input
                type="text"
                readOnly
                value={result.invite_link}
                className="flex-1 px-3 py-2 text-sm font-mono border rounded-md bg-gray-50 dark:bg-gray-800"
              />
              <button
                onClick={handleCopy}
                className="px-3 py-2 text-sm border rounded-md hover:bg-gray-50 dark:hover:bg-gray-800 inline-flex items-center gap-1"
              >
                {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
