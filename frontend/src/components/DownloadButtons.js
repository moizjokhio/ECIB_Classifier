import React, { useState } from 'react';
import { downloadFile } from '../api';

const DownloadButtons = ({ outputFile, cleanFile, trueCount, totalCount }) => {
  const [downloadingAll, setDownloadingAll] = useState(false);
  const [downloadingClean, setDownloadingClean] = useState(false);

  const handleDownloadAll = async () => {
    if (!outputFile) return;
    
    setDownloadingAll(true);
    try {
      await downloadFile(outputFile);
    } catch (error) {
      console.error('Download failed:', error);
      alert('Failed to download file. Please try again.');
    } finally {
      setDownloadingAll(false);
    }
  };

  const handleDownloadClean = async () => {
    if (!cleanFile) return;
    
    setDownloadingClean(true);
    try {
      await downloadFile(cleanFile);
    } catch (error) {
      console.error('Download failed:', error);
      alert('Failed to download file. Please try again.');
    } finally {
      setDownloadingClean(false);
    }
  };

  return (
    <div className="bg-white rounded-xl shadow-lg p-6 mb-8">
      <h3 className="text-lg font-semibold text-gray-800 mb-4">
        Download Results
      </h3>
      
      <div className="flex flex-wrap gap-4">
        {/* Download All Button */}
        <button
          onClick={handleDownloadAll}
          disabled={!outputFile || downloadingAll}
          className={`
            flex items-center space-x-3 px-6 py-3 rounded-lg font-medium
            transition-all duration-200 shadow-md hover:shadow-lg
            ${!outputFile || downloadingAll
              ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
              : 'bg-blue-600 text-white hover:bg-blue-700'
            }
          `}
        >
          {downloadingAll ? (
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent" />
          ) : (
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
          )}
          <div className="text-left">
            <p className="font-semibold">Download Full Excel</p>
            <p className="text-xs opacity-80">{totalCount} records (all results)</p>
          </div>
        </button>

        {/* Download Clean Button */}
        <button
          onClick={handleDownloadClean}
          disabled={!cleanFile || downloadingClean || trueCount === 0}
          className={`
            flex items-center space-x-3 px-6 py-3 rounded-lg font-medium
            transition-all duration-200 shadow-md hover:shadow-lg
            ${!cleanFile || downloadingClean || trueCount === 0
              ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
              : 'bg-green-600 text-white hover:bg-green-700'
            }
          `}
        >
          {downloadingClean ? (
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent" />
          ) : (
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          )}
          <div className="text-left">
            <p className="font-semibold">Download Clean (TRUE Only)</p>
            <p className="text-xs opacity-80">{trueCount} records (approved only)</p>
          </div>
        </button>
      </div>

      {/* File info */}
      <div className="mt-4 pt-4 border-t border-gray-200">
        <div className="flex flex-wrap gap-4 text-sm text-gray-500">
          {outputFile && (
            <div className="flex items-center space-x-2">
              <svg className="w-4 h-4 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <span>{outputFile}</span>
            </div>
          )}
          {cleanFile && (
            <div className="flex items-center space-x-2">
              <svg className="w-4 h-4 text-green-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <span>{cleanFile}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default DownloadButtons;
