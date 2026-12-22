'use client';

import Script from 'next/script';
import React from 'react';

interface DutaiWaffleProps {
  current?: 'manage' | 'lms' | 'meetly' | 'data' | string;
}

export function DutaiWaffle({ current = 'meetly' }: DutaiWaffleProps) {
  return (
    <div className="relative z-40 isolate inline-flex items-center">
      <Script src="https://workspace.dutai.io.vn/waffle.js" strategy="lazyOnload" />
      {/* @ts-ignore Custom Web Component */}
      <dutai-waffle current={current} />
    </div>
  );
}

export default DutaiWaffle;
