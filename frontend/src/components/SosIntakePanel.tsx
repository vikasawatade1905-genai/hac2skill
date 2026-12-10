import { MessageSquareWarning, Play } from 'lucide-react';
import type { ParsedEmergencyResponse } from '../types';

export const SAMPLE_SOS = [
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

interface SosIntakePanelProps {
  rawSos: string;
  onChangeRawSos: (value: string) => void;
  onParseSos: () => void;
  parsing: boolean;
  parsed: ParsedEmergencyResponse | null;
}

/** Multilingual SOS intake card allowing operators to test sample alerts or paste raw distress messages. */
export function SosIntakePanel({
  rawSos,
  onChangeRawSos,
  onParseSos,
  parsing,
  parsed,
}: SosIntakePanelProps) {
  return (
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
            onClick={() => onChangeRawSos(s.text)}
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
        onChange={(e) => onChangeRawSos(e.target.value)}
        rows={4}
        className="w-full rounded-lg bg-[#FFFBF7] border border-[#E8C9B5] p-3 text-xs text-[#2B1D16] focus:outline-none focus:border-[#C2410C]"
        placeholder="Paste raw WhatsApp / SMS emergency message..."
      />
      <button
        type="button"
        onClick={onParseSos}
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
  );
}
