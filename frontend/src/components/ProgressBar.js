import React from 'react';

const ProgressBar = ({ uploadProgress, isProcessing, total, processed }) => {
  return (
    <div className="space-y-4">
      {/* Upload Progress */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-gray-700">
            Uploading files...
          </span>
          <span className="text-sm text-gray-500">{uploadProgress}%</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2.5">
          <div
            className="bg-blue-600 h-2.5 rounded-full transition-all duration-300"
            style={{ width: `${uploadProgress}%` }}
          ></div>
        </div>
      </div>

      {/* Processing Status */}
      {isProcessing && (
        <div className="flex items-center space-x-3 p-4 bg-blue-50 rounded-lg">
          {/* Spinner */}
          <div className="animate-spin rounded-full h-6 w-6 border-2 border-blue-600 border-t-transparent"></div>
          
          <div className="flex-1">
            <p className="text-sm font-medium text-blue-800">
              Processing ECIB documents...
            </p>
            <p className="text-xs text-blue-600">
              Extracting data and running classification
            </p>
          </div>

          {/* File counter */}
          <div className="text-right">
            <p className="text-sm font-bold text-blue-800">
              {processed} / {total}
            </p>
            <p className="text-xs text-blue-600">files</p>
          </div>
        </div>
      )}

      {/* Processing Steps */}
      {isProcessing && (
        <div className="grid grid-cols-4 gap-4 mt-4">
          <ProcessingStep
            step={1}
            title="Upload"
            description="Receiving files"
            active={uploadProgress < 100}
            completed={uploadProgress === 100}
          />
          <ProcessingStep
            step={2}
            title="Extract"
            description="Reading PDFs"
            active={uploadProgress === 100 && processed < total * 0.33}
            completed={processed >= total * 0.33}
          />
          <ProcessingStep
            step={3}
            title="Analyze"
            description="Regex + BERT"
            active={processed >= total * 0.33 && processed < total * 0.66}
            completed={processed >= total * 0.66}
          />
          <ProcessingStep
            step={4}
            title="Complete"
            description="Generating output"
            active={processed >= total * 0.66 && processed < total}
            completed={processed === total}
          />
        </div>
      )}
    </div>
  );
};

const ProcessingStep = ({ step, title, description, active, completed }) => {
  return (
    <div
      className={`
        p-3 rounded-lg border-2 transition-all duration-300
        ${completed
          ? 'border-green-500 bg-green-50'
          : active
          ? 'border-blue-500 bg-blue-50 animate-pulse'
          : 'border-gray-200 bg-white'
        }
      `}
    >
      <div className="flex items-center space-x-2 mb-1">
        <div
          className={`
            w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold
            ${completed
              ? 'bg-green-500 text-white'
              : active
              ? 'bg-blue-500 text-white'
              : 'bg-gray-200 text-gray-500'
            }
          `}
        >
          {completed ? (
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
          ) : (
            step
          )}
        </div>
        <span
          className={`text-sm font-medium ${
            completed ? 'text-green-700' : active ? 'text-blue-700' : 'text-gray-500'
          }`}
        >
          {title}
        </span>
      </div>
      <p
        className={`text-xs ${
          completed ? 'text-green-600' : active ? 'text-blue-600' : 'text-gray-400'
        }`}
      >
        {description}
      </p>
    </div>
  );
};

export default ProgressBar;
