import React from 'react'
export const Sheet: React.FC<{ children: React.ReactNode }> = ({ children }) => <>{children}</>
export const SheetContent: React.FC<{ children: React.ReactNode }> = ({ children }) => <div className="card p-3">{children}</div>

