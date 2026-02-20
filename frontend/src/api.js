import axios from 'axios';

// API base URL - adjust based on environment
const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

// Create axios instance
const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 600000, // 10 minutes for large batches
});

/**
 * Upload files for processing
 * @param {FormData} formData - Form data with files
 * @param {Function} onUploadProgress - Progress callback
 * @returns {Promise<Object>} Processing results
 */
export const uploadFiles = async (formData, onUploadProgress) => {
  try {
    const response = await api.post('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress,
    });
    return response.data;
  } catch (error) {
    console.error('Upload error:', error);
    throw error;
  }
};

/**
 * Get current processing status
 * @returns {Promise<Object>} Status object
 */
export const getProcessingStatus = async () => {
  try {
    const response = await api.get('/status');
    return response.data;
  } catch (error) {
    console.error('Status error:', error);
    throw error;
  }
};

/**
 * Get download URL for a file
 * @param {string} filename - File name to download
 * @returns {string} Download URL
 */
export const getDownloadUrl = (filename) => {
  return `${API_BASE_URL}/download/${filename}`;
};

/**
 * Download a file
 * @param {string} filename - File name to download
 */
export const downloadFile = async (filename) => {
  try {
    const response = await api.get(`/download/${filename}`, {
      responseType: 'blob',
    });
    
    // Create download link
    const blob = new Blob([response.data], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    const downloadUrl = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(downloadUrl);
  } catch (error) {
    console.error('Download error:', error);
    throw error;
  }
};

/**
 * List available output files
 * @returns {Promise<Array>} List of files
 */
export const listFiles = async () => {
  try {
    const response = await api.get('/files');
    return response.data.files;
  } catch (error) {
    console.error('List files error:', error);
    throw error;
  }
};

/**
 * Delete an output file
 * @param {string} filename - File to delete
 * @returns {Promise<Object>} Result
 */
export const deleteFile = async (filename) => {
  try {
    const response = await api.delete(`/files/${filename}`);
    return response.data;
  } catch (error) {
    console.error('Delete error:', error);
    throw error;
  }
};

/**
 * Health check
 * @returns {Promise<Object>} Health status
 */
export const healthCheck = async () => {
  try {
    const response = await api.get('/health');
    return response.data;
  } catch (error) {
    console.error('Health check error:', error);
    throw error;
  }
};

export default api;
