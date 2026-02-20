import React, { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';

const FileUploader = ({ files, onFilesSelected, disabled, maxFiles = 2000 }) => {
  const onDrop = useCallback(
    (acceptedFiles) => {
      // Filter for PDF files only
      const pdfFiles = acceptedFiles.filter(
        (file) => file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
      );

      if (pdfFiles.length !== acceptedFiles.length) {
        alert('Some files were skipped. Only PDF files are accepted.');
      }

      // Limit to max files
      if (pdfFiles.length > maxFiles) {
        alert(`Maximum ${maxFiles} files allowed. Only first ${maxFiles} will be processed.`);
        onFilesSelected(pdfFiles.slice(0, maxFiles));
      } else {
        onFilesSelected(pdfFiles);
      }
    },
    [onFilesSelected, maxFiles]
  );

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
    },
    disabled,
    maxFiles,
  });

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const totalSize = files.reduce((acc, file) => acc + file.size, 0);

  return (
    <div className="space-y-4">
      {/* Drop zone */}
      <div
        {...getRootProps()}
        className={`
          relative border-2 border-dashed rounded-xl p-8 text-center cursor-pointer
          transition-all duration-200 ease-in-out
          ${isDragActive && !isDragReject
            ? 'border-blue-500 bg-blue-50'
            : isDragReject
            ? 'border-red-500 bg-red-50'
            : disabled
            ? 'border-gray-200 bg-gray-50 cursor-not-allowed'
            : 'border-gray-300 bg-white hover:border-blue-400 hover:bg-blue-50'
          }
        `}
      >
        <input {...getInputProps()} />

        <div className="space-y-4">
          {/* Upload icon */}
          <div className="mx-auto w-16 h-16 rounded-full bg-blue-100 flex items-center justify-center">
            <svg
              className={`w-8 h-8 ${isDragActive ? 'text-blue-600' : 'text-blue-500'}`}
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"
              />
            </svg>
          </div>

          {/* Text */}
          {isDragActive ? (
            <p className="text-lg font-medium text-blue-600">
              Drop the files here...
            </p>
          ) : (
            <>
              <p className="text-lg font-medium text-gray-700">
                Drag & drop ECIB PDF files here
              </p>
              <p className="text-sm text-gray-500">
                or click to select files (up to {maxFiles} PDFs)
              </p>
            </>
          )}

          {/* Supported format */}
          <p className="text-xs text-gray-400">
            Supported format: PDF
          </p>
        </div>
      </div>

      {/* Selected files list */}
      {files.length > 0 && (
        <div className="bg-gray-50 rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-medium text-gray-700">
              Selected Files ({files.length})
            </h3>
            <span className="text-xs text-gray-500">
              Total: {formatFileSize(totalSize)}
            </span>
          </div>

          <div className="max-h-48 overflow-y-auto space-y-2">
            {files.slice(0, 10).map((file, index) => (
              <div
                key={`${file.name}-${index}`}
                className="flex items-center justify-between py-2 px-3 bg-white rounded-lg border border-gray-200"
              >
                <div className="flex items-center space-x-3">
                  <svg
                    className="w-5 h-5 text-red-500"
                    fill="currentColor"
                    viewBox="0 0 20 20"
                  >
                    <path
                      fillRule="evenodd"
                      d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
                      clipRule="evenodd"
                    />
                  </svg>
                  <span className="text-sm text-gray-700 truncate max-w-xs">
                    {file.name}
                  </span>
                </div>
                <span className="text-xs text-gray-500">
                  {formatFileSize(file.size)}
                </span>
              </div>
            ))}

            {files.length > 10 && (
              <div className="text-center py-2 text-sm text-gray-500">
                ... and {files.length - 10} more files
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default FileUploader;
