import React, { useState, useCallback } from 'react';
import Header from './components/Header';
import FileUploader from './components/FileUploader';
import ProgressBar from './components/ProgressBar';
import ResultsTable from './components/ResultsTable';
import Summary from './components/Summary';
import DownloadButtons from './components/DownloadButtons';
import { uploadFiles } from './api';

function App() {
  const [files, setFiles] = useState([]);
  const [isUploading, setIsUploading] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [progress, setProgress] = useState({ uploaded: 0, processed: 0, total: 0 });
  const [results, setResults] = useState([]);
  const [summary, setSummary] = useState(null);
  const [outputFiles, setOutputFiles] = useState({ output: null, clean: null });
  const [error, setError] = useState(null);

  const handleFilesSelected = useCallback((selectedFiles) => {
    setFiles(selectedFiles);
    setError(null);
    setResults([]);
    setSummary(null);
    setOutputFiles({ output: null, clean: null });
  }, []);

  const handleUpload = useCallback(async () => {
    if (files.length === 0) {
      setError('Please select files to upload');
      return;
    }

    setIsUploading(true);
    setIsProcessing(true);
    setError(null);
    setProgress({ uploaded: 0, processed: 0, total: files.length });

    try {
      // Create form data
      const formData = new FormData();
      files.forEach((file) => {
        formData.append('files', file);
      });

      // Upload and process files
      const response = await uploadFiles(formData, (progressEvent) => {
        const percentCompleted = Math.round(
          (progressEvent.loaded * 100) / progressEvent.total
        );
        setProgress((prev) => ({ ...prev, uploaded: percentCompleted }));
      });

      if (response.success) {
        setResults(response.results);
        setSummary(response.summary);
        setOutputFiles({
          output: response.output_file,
          clean: response.clean_file,
        });
        setProgress({ uploaded: 100, processed: 100, total: files.length });
      } else {
        setError(response.message || 'Processing failed');
      }
    } catch (err) {
      console.error('Upload error:', err);
      setError(err.response?.data?.detail || err.message || 'Upload failed');
    } finally {
      setIsUploading(false);
      setIsProcessing(false);
    }
  }, [files]);

  const handleClear = useCallback(() => {
    setFiles([]);
    setResults([]);
    setSummary(null);
    setOutputFiles({ output: null, clean: null });
    setError(null);
    setProgress({ uploaded: 0, processed: 0, total: 0 });
  }, []);

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <Header />
      
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Upload Section */}
        <div className="bg-white rounded-xl shadow-lg p-6 mb-8">
          <h2 className="text-xl font-semibold text-gray-800 mb-4">
            Upload ECIB Documents
          </h2>
          
          <FileUploader
            files={files}
            onFilesSelected={handleFilesSelected}
            disabled={isUploading || isProcessing}
            maxFiles={2000}
          />
          
          {files.length > 0 && !isProcessing && (
            <div className="mt-4 flex items-center justify-between">
              <span className="text-sm text-gray-600">
                {files.length} file{files.length !== 1 ? 's' : ''} selected
              </span>
              <div className="space-x-3">
                <button
                  onClick={handleClear}
                  className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
                >
                  Clear
                </button>
                <button
                  onClick={handleUpload}
                  className="px-6 py-2 text-sm font-medium text-white bg-blue-600 rounded-lg hover:bg-blue-700 transition-colors shadow-md hover:shadow-lg"
                >
                  Process Files
                </button>
              </div>
            </div>
          )}
          
          {error && (
            <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg">
              <p className="text-sm text-red-700">{error}</p>
            </div>
          )}
        </div>
        
        {/* Progress Section */}
        {(isUploading || isProcessing) && (
          <div className="bg-white rounded-xl shadow-lg p-6 mb-8">
            <ProgressBar
              uploadProgress={progress.uploaded}
              isProcessing={isProcessing}
              total={progress.total}
              processed={progress.processed}
            />
          </div>
        )}
        
        {/* Results Section */}
        {results.length > 0 && (
          <>
            {/* Summary */}
            {summary && (
              <Summary summary={summary} />
            )}
            
            {/* Download Buttons */}
            <DownloadButtons
              outputFile={outputFiles.output}
              cleanFile={outputFiles.clean}
              trueCount={summary?.true_count || 0}
              totalCount={summary?.total || 0}
            />
            
            {/* Results Table */}
            <div className="bg-white rounded-xl shadow-lg overflow-hidden">
              <div className="p-6 border-b border-gray-200">
                <h2 className="text-xl font-semibold text-gray-800">
                  Processing Results
                </h2>
                <p className="text-sm text-gray-500 mt-1">
                  Showing {results.length} processed documents
                </p>
              </div>
              <ResultsTable results={results} />
            </div>
          </>
        )}
      </main>
      
      {/* Footer */}
      <footer className="bg-white border-t border-gray-200 mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <p className="text-center text-sm text-gray-500">
            ECIB Classification System • Powered by UBL Agentic AI Team
          </p>
        </div>
      </footer>
    </div>
  );
}

export default App;
