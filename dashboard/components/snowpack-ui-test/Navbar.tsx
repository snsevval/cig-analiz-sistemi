import { CheckCircle2 } from 'lucide-react';

interface NavbarProps {
  currentStep: number;
}

export function Navbar({ currentStep }: NavbarProps) {
  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-gradient-to-r from-[#0A1A2F] to-[#0F2B3F] border-b border-white/5 backdrop-blur-xl">
      <div className="container mx-auto px-6 py-4">
        <div className="flex items-center justify-between">
          
          {/* Logo */}
          <div className="flex items-center gap-3">
            <span className="bg-gradient-to-r from-[#00E5FF] to-[#00BFA5] bg-clip-text text-transparent">
              MeteoSens
            </span>
          </div>

          {/* right side */}
          <div className="flex items-center gap-6">

            {/* Email FIRST now */}
            <div className="flex items-center gap-2 px-4 py-2 bg-white/5 backdrop-blur-sm rounded-full border border-white/10">
              <CheckCircle2 className="w-4 h-4 text-[#00BFA5]" />
              <span className="text-sm text-gray-300">analyst@meteosens.io</span>
            </div>

            {/* Step indicator moved to second */}
            <div className="flex items-center gap-3 px-4 py-2 bg-white/5 backdrop-blur-sm rounded-full border border-white/10">
              <div className="relative">
                <div className="w-2 h-2 bg-[#00E5FF] rounded-full animate-pulse"></div>
                <div className="absolute inset-0 w-2 h-2 bg-[#00E5FF] rounded-full blur-sm"></div>
              </div>

              <span className="text-sm text-gray-300">
                Step <span className="text-[#00E5FF]">{currentStep}</span>/4
              </span>
            </div>

          </div>

        </div>
      </div>
    </nav>
  );
}
