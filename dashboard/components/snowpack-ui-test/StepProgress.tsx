import { Check } from 'lucide-react';

interface StepProgressProps {
  currentStep: number;
}

const bebas = "'Bebas Neue', 'Courier New', monospace"

const steps = [
  { id: 1, label: 'SMET Oluştur', short: 'SMET' },
  { id: 2, label: 'Snowpack Çalıştır', short: 'Snowpack' },
  { id: 3, label: 'NiViz ile Görselleştir', short: 'NiViz' },
];

export function StepProgress({ currentStep }: StepProgressProps) {
  return (
    <div className="relative">
      <div style={{
        background: 'rgba(0, 0, 0, 1)',
        backdropFilter: 'blur(24px)',
        WebkitBackdropFilter: 'blur(24px)',
        borderRadius: '16px',
        border: '1px solid rgba(255,255,255,0.07)',
        padding: '2rem',
        boxShadow: '0 8px 32px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.04)',
      }}>
        <div className="relative">
          {/* Connector line */}
          <div className="absolute top-6 left-0 right-0 h-[2px] bg-white/10">
            <div
              className="h-full bg-gradient-to-r from-[#00E5FF] to-[#00BFA5] transition-all duration-500"
              style={{ width: `${((currentStep - 1) / (steps.length - 1)) * 100}%` }}
            />
          </div>

          {/* Steps */}
          <div className="relative flex justify-between">
            {steps.map((step) => {
              const isCompleted = step.id < currentStep;
              const isCurrent = step.id === currentStep;

              return (
                <div key={step.id} className="flex flex-col items-center gap-3">
                  {/* Step circle */}
                  <div className="relative">
                    {isCurrent && (
                      <>
                        <div className="absolute inset-0 bg-[#00E5FF] rounded-full blur-lg opacity-50 animate-pulse" />
                        <div className="absolute inset-0 bg-[#00E5FF] rounded-full blur-xl opacity-30" />
                      </>
                    )}
                    <div
                      className={`
                        relative w-12 h-12 rounded-full flex items-center justify-center transition-all duration-300
                        ${
                          isCompleted
                            ? 'bg-gradient-to-br from-[#00E5FF] to-[#00BFA5] border-2 border-[#00BFA5]'
                            : isCurrent
                            ? 'bg-gradient-to-br from-[#00E5FF] to-[#00BFA5] border-2 border-[#00E5FF] shadow-lg shadow-[#00E5FF]/30'
                            : 'bg-[#1A2B3F] border-2 border-white/20'
                        }
                      `}
                    >
                      {isCompleted ? (
                        <Check className="w-6 h-6 text-white" strokeWidth={3} />
                      ) : (
                        <span style={{ fontFamily: bebas, fontSize: '1.1rem', letterSpacing: '0.1em' }}
                          className={isCurrent ? 'text-white' : 'text-gray-500'}>
                          {step.id}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Label and fraction */}
                  <div className="flex flex-col items-center gap-1 min-w-[120px]">
                    <span
                      style={{ fontFamily: bebas, letterSpacing: '0.2em', fontSize: '0.95rem' }}
                      className={`text-center transition-colors ${
                        isCompleted || isCurrent ? 'text-gray-200' : 'text-gray-500'
                      }`}
                    >
                      {step.label}
                    </span>
                    <span
                      style={{ fontFamily: bebas, letterSpacing: '0.15em', fontSize: '0.75rem' }}
                      className={`transition-colors ${
                        isCurrent ? 'text-[#00E5FF]' : isCompleted ? 'text-[#00BFA5]' : 'text-gray-600'
                      }`}
                    >
                      {step.id}/3
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}