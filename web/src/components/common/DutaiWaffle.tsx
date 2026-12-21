'use client';

import Script from 'next/script';
import React from 'react';

interface DutaiWaffleProps {
  current?: 'manage' | 'lms' | 'meetly' | 'data' | string;
}

export function DutaiWaffle({ current = 'meetly' }: DutaiWaffleProps) {
  return (
    <>
      <Script src="https://workspace.dutai.io.vn/waffle.js" strategy="lazyOnload" />
      {/* @ts-ignore Custom Web Component */}
      <dutai-waffle current={current} />
    </>
  );
}

export default DutaiWaffle;
