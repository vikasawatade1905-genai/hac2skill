import { useState } from 'react';
import { Check, HelpCircle, MessageSquareWarning, Play, Scale, Send, X } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardState, ParsedEmergencyResponse, SeverityLevel } from '../types';
import { formatTime, severityBadgeClass, statusBadgeClass } from '../utils/format';

interface RequestsPageProps {
  state: DashboardState;
  onRefresh: () => void;
  onInspectOperation: (opId: string) => void;
}

const SAMPLE_SOS = [
  {
    label: 'English WhatsApp SOS',
    text: 'Water entered houses near Whitefield main road, around 500 people stuck, kids and elderly, no drinking water',
  },
  {
    label: 'Hindi SOS',
    text: 'व्हाइटफील्ड में भारी बाढ़, लगभग 350 लोग फंसे हैं, बच्चे और बुजुर्ग हैं, पानी और दवा चाहिए',
  },
  {
    label: 'Kannada SOS',
    text: 'ವೈಟ್‌ಫೀಲ್ಡ್ ಪ್ರವಾಹ 300 ಜನರು ಸಿಲುಕಿದ್ದಾರೆ ಮಕ್ಕಳು ಮತ್ತು ವೃದ್ಧರು ಕುಡಿಯುವ ನೀರು ಬೇಕು',
  },
  {
    label: 'Hyderabad SOS',
    text: 'Severe Musi flooding near Gachibowli and HITEC City Hyderabad, 450 people stranded including kids, need water and medical kits',
  },
  {
    label: 'Telugu SOS',
    text: 'గచ్చిబౌలి హైదరాబాద్ వరద 400 మంది చిక్కుకున్నారు పిల్లలు మరియు వృద్ధులు ఉన్నారు తాగునీరు కావాలి',
  },
];

export function RequestsPage({ state, onRefresh, onInspectOperation }: RequestsPageProps) {
  const [rawSos, setRawSos] = useState(SAMPLE_SOS[0].text);
  const [parsed, setParsed] = useState<ParsedEmergencyResponse | null>(null);
  const [parsing, setParsing] = useState(false);

  const [title, setTitle] = useState('Whitefield Monsoon Flood Relief');
  const [disasterType, setDisasterType] = useState('Flood');
  const [zoneCode, setZoneCode] = useState('B');
  const [affectedPeople, setAffectedPeople] = useState(500);
  const [severity, setSeverity] = useState<SeverityLevel>('CRITICAL');
  const [waterQty, setWaterQty] = useState(1000);
  const [foodQty, setFoodQty] = useState(500);
  const [medQty, setMedQty] = useState(100);
  const [description, setDescription] = useState('Flash flooding impacting residential shelters; urgent water, food and trauma kits required.');

  const [submitting, setSubmitting] = useState(false);
  const [triageRes, setTriageRes] = useState<{ ranked_outcomes: Array<Record<string, unknown>>; triage_explanation: string } | null>(null);
  const [triaging, setTriaging] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const handlePeopleChange = (val: number) => {
    const p = Math.max(1, val);
    setAffectedPeople(p);
    setWaterQty(p * 2);
    setFoodQty(p * 1);
    setMedQty(Math.max(1, Math.ceil(p * 0.2)));
  };

  const handleParseSos = async () => {
    setParsing(true);
    setFeedback(null);
    try {
      const res = await api.parseRequest(rawSos);
      setParsed(res);
      setTitle(res.title);
      setDisasterType(res.disaster_type);
      setZoneCode(res.zone_code);
      setAffectedPeople(res.affected_people);
      setSeverity(res.severity);
      setWaterQty(res.items_requested.drinking_water ?? res.affected_people * 2);
      setFoodQty(res.items_requested.food_packets ?? res.affected_people);
      setMedQty(res.items_requested.medical_kits ?? Math.ceil(res.affected_people * 0.2));
      setDescription(res.description);
    } catch (e) {
      setFeedback(e instanceof Error ? e.message : 'Failed to parse SOS message');
    } finally {
      setParsing(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback(null);
    try {
      const res = await api.createRequest({
        title,
        disaster_type: disasterType,
        zone_code: zoneCode,
        affected_people: affectedPeople,
        severity,
        items_requested: {
          drinking_water: waterQty,
          food_packets: foodQty,
          medical_kits: medQty,
        },
        vulnerable_groups: parsed?.vulnerable_groups || [],
        description,
        auto_plan: true,
      });
      setFeedback(`Created & orchestrated Operation ${res.operation_id} (Request ${res.request_id}).`);
      onRefresh();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Request creation failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleTriage = async () => {
    setTriaging(true);
    setFeedback(null);
    try {
      const res = await api.runTriage();
      setTriageRes(res);
      onRefresh();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Triage failed');
    } finally {
      setTriaging(false);
    }
  };

  const handleApprove = async (reqId: string) => {
    await api.approveRequest(reqId);
    onRefresh();
  };

  const handleReject = async (reqId: string) => {
    await api.rejectRequest(reqId);
    onRefresh();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-[#2B1D16]">Emergency Requests, NLP Intake &amp; Multi-Incident Triage</h2>
          <p className="text-xs text-[#5C473D]">
            Paste messy English/Hindi/Kannada/Telugu SOS alerts, submit structured relief requests, or test scarcity triage.
          </p>
        </div>
        <button
          type="button"
          onClick={handleTriage}
          disabled={triaging}
          className="px-3.5 py-2 rounded-lg text-xs font-semibold bg-amber-100 hover:bg-amber-200/70 text-amber-900 border border-amber-300 cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
        >
          <Scale className="w-4 h-4" aria-hidden="true" />
          {triaging ? 'Running Triage...' : 'Run Triage Scenario (2 Simultaneous Disasters)'}
        </button>
      </div>

      {feedback && (
        <div role="status" aria-live="polite" className="rounded-lg border border-[#EAA582] bg-[#FFE8D6] px-4 py-2.5 text-xs font-medium text-[#9A3412]">
          {feedback}
        </div>
      )}

      {triageRes && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 space-y-3 shadow-xs">
          <div className="text-xs font-bold text-amber-900 uppercase tracking-wider">
            Multi-Incident Scarcity Triage Result
          </div>
          <p className="text-xs text-[#2B1D16]">{triageRes.triage_explanation}</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {triageRes.ranked_outcomes.map((o, idx) => (
              <div key={idx} className="rounded-lg border border-[#E8C9B5] bg-white p-3 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-[#C2410C]">
                    Rank #{String(o.rank)} — {String(o.title)}
                  </span>
                  <span className="font-mono font-semibold text-amber-800">Score {String(o.priority_score)}</span>
                </div>
                <div className="text-[#5C473D]">
                  Zone {String(o.zone_code)} · {String(o.severity)} · {String(o.affected_people)} people · Coverage {String(o.coverage_pct)}%
                </div>
                <div className="text-[#2B1D16]">{String(o.reasoning)}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* NLP SOS Intake */}
        <div className="lg:col-span-5 rounded-xl border border-[#E8C9B5] bg-white p-4 space-y-3 shadow-xs">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#C2410C]">
            <MessageSquareWarning className="w-4 h-4" aria-hidden="true" />
            Messy SOS Intake (EN / HI / KN / TE)
          </div>
          <div className="flex flex-wrap gap-1.5">
            {SAMPLE_SOS.map((s) => (
              <button
                key={s.label}
                type="button"
                onClick={() => setRawSos(s.text)}
                className="px-2 py-1 rounded text-[11px] font-medium bg-[#FFF4EB] hover:bg-[#FFE3D0] text-[#4A352B] border border-[#E8C9B5] cursor-pointer"
              >
                {s.label}
              </button>
            ))}
          </div>
          <label htmlFor="sos-raw-textarea" className="sr-only">
            Raw Emergency SOS Message
          </label>
          <textarea
            id="sos-raw-textarea"
            value={rawSos}
            onChange={(e) => setRawSos(e.target.value)}
            rows={4}
            className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] p-3 text-xs text-[#2B1D16] focus:outline-none focus:border-[#C2410C]"
            placeholder="Paste raw WhatsApp / SMS emergency message..."
          />
          <button
            type="button"
            onClick={handleParseSos}
            disabled={parsing}
            className="w-full py-2 rounded-lg text-xs font-semibold bg-[#FFE3D0] hover:bg-[#FFD3B6] text-[#9A3412] border border-[#EAA582] cursor-pointer flex items-center justify-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" aria-hidden="true" />
            {parsing ? 'Parsing...' : 'Parse SOS Message into Form'}
          </button>

          {parsed && (
            <div role="status" className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-xs space-y-1">
              <div className="flex items-center justify-between text-emerald-900 font-mono font-semibold text-[11px]">
                <span>Parsed ({parsed.mode}) · lang={parsed.language_detected}</span>
                <span>conf {Math.round(parsed.confidence * 100)}%</span>
              </div>
              <div className="text-[#2B1D16]">{parsed.reasoning}</div>
            </div>
          )}
        </div>

        {/* Request Form */}
        <form onSubmit={handleCreate} className="lg:col-span-7 rounded-xl border border-[#E8C9B5] bg-white p-4 space-y-3 shadow-xs">
          <div className="text-xs font-bold uppercase tracking-wider text-[#2B1D16]">
            Create &amp; Orchestrate Emergency Request
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-[#5C473D] font-medium">Title</span>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
                className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-3 py-2 text-[#2B1D16]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#5C473D] font-medium">Disaster Type</span>
              <select
                value={disasterType}
                onChange={(e) => setDisasterType(e.target.value)}
                className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-3 py-2 text-[#2B1D16]"
              >
                {['Flood', 'Earthquake', 'Fire', 'Cyclone', 'Landslide', 'Other'].map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-[#5C473D] font-medium">Zone</span>
              <select
                value={zoneCode}
                onChange={(e) => setZoneCode(e.target.value)}
                className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-3 py-2 text-[#2B1D16]"
              >
                {state.zones.map((z) => (
                  <option key={z.code} value={z.code}>
                    Zone {z.code} — {z.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-[#5C473D] font-medium">Severity</span>
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
                className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-3 py-2 text-[#2B1D16]"
              >
                {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-[#5C473D] font-medium">Affected People</span>
              <input
                type="number"
                min={1}
                value={affectedPeople}
                onChange={(e) => handlePeopleChange(Number(e.target.value))}
                className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-3 py-2 text-[#2B1D16]"
              />
            </label>
            <div className="grid grid-cols-3 gap-2">
              <label className="space-y-1">
                <span className="text-[#5C473D] font-medium">Water</span>
                <input
                  type="number"
                  min={0}
                  value={waterQty}
                  onChange={(e) => setWaterQty(Number(e.target.value))}
                  className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-2 py-2 text-[#2B1D16]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#5C473D] font-medium">Food</span>
                <input
                  type="number"
                  min={0}
                  value={foodQty}
                  onChange={(e) => setFoodQty(Number(e.target.value))}
                  className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-2 py-2 text-[#2B1D16]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#5C473D] font-medium">Med Kits</span>
                <input
                  type="number"
                  min={0}
                  value={medQty}
                  onChange={(e) => setMedQty(Number(e.target.value))}
                  className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-2 py-2 text-[#2B1D16]"
                />
              </label>
            </div>
          </div>

          <label className="block space-y-1 text-xs">
            <span className="text-[#5C473D] font-medium">Description</span>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] px-3 py-2 text-[#2B1D16]"
            />
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-white cursor-pointer flex items-center justify-center gap-1.5 disabled:opacity-50"
          >
            <Send className="w-3.5 h-3.5" aria-hidden="true" />
            {submitting ? 'Dispatching Swarm...' : 'CREATE EMERGENCY REQUEST'}
          </button>
        </form>
      </div>

      {/* Existing Requests & Plans */}
      <div className="rounded-xl border border-[#E8C9B5] bg-white overflow-hidden shadow-xs">
        <div className="px-4 py-3 border-b border-[#F0CFC0] bg-[#FFF6EE] text-xs font-bold uppercase tracking-wider text-[#2B1D16]">
          Emergency Requests &amp; Swarm Plans ({state.requests.length})
        </div>
        <div className="divide-y divide-[#F5E4D8]">
          {state.requests.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#5C473D]">No emergency requests yet.</div>
          ) : (
            state.requests.map((r) => (
              <div key={r.id} className="p-4 text-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm text-[#2B1D16]">{r.title}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${severityBadgeClass(r.severity)}`}>
                      {r.severity}
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${statusBadgeClass(r.status)}`}>
                      {r.status}
                    </span>
                    <span className="font-mono text-[#5C473D]">{r.operation_id}</span>
                  </div>
                  <div className="text-[#5C473D]">
                    Zone {r.zone_code} · {r.affected_people} people · Priority {r.priority_score} · {formatTime(r.created_at)}
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {r.status === 'PENDING_APPROVAL' && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleApprove(r.id)}
                        className="px-2.5 py-1.5 rounded-lg bg-emerald-100 text-emerald-900 border border-emerald-300 hover:bg-emerald-200/70 cursor-pointer flex items-center gap-1"
                      >
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReject(r.id)}
                        className="px-2.5 py-1.5 rounded-lg bg-rose-100 text-rose-900 border border-rose-300 hover:bg-rose-200/70 cursor-pointer flex items-center gap-1"
                      >
                        <X className="w-3.5 h-3.5" aria-hidden="true" />
                        Reject
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    onClick={() => onInspectOperation(r.operation_id)}
                    className="px-2.5 py-1.5 rounded-lg bg-[#FFE8D6] text-[#9A3412] border border-[#EAA582] hover:bg-[#FFD8BC] cursor-pointer flex items-center gap-1 font-semibold"
                  >
                    <HelpCircle className="w-3.5 h-3.5" aria-hidden="true" />
                    Why?
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
