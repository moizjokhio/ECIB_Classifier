import React, { useState, useMemo } from 'react';

const ResultsTable = ({ results }) => {
  const [sortConfig, setSortConfig] = useState({ key: null, direction: 'asc' });
  const [filter, setFilter] = useState('all'); // 'all', 'true', 'false'
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 50;

  // Sort and filter data
  const processedData = useMemo(() => {
    let data = [...results];

    // Apply filter
    if (filter === 'true') {
      data = data.filter((item) => item.true_false === 'TRUE');
    } else if (filter === 'false') {
      data = data.filter((item) => item.true_false === 'FALSE');
    }

    // Apply search
    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      data = data.filter(
        (item) =>
          item.filename?.toLowerCase().includes(term) ||
          item.cnic?.toLowerCase().includes(term) ||
          item.customer_name?.toLowerCase().includes(term)
      );
    }

    // Apply sort
    if (sortConfig.key) {
      data.sort((a, b) => {
        const aVal = a[sortConfig.key] ?? '';
        const bVal = b[sortConfig.key] ?? '';

        if (aVal < bVal) return sortConfig.direction === 'asc' ? -1 : 1;
        if (aVal > bVal) return sortConfig.direction === 'asc' ? 1 : -1;
        return 0;
      });
    }

    return data;
  }, [results, sortConfig, filter, searchTerm]);

  // Pagination
  const totalPages = Math.ceil(processedData.length / itemsPerPage);
  const paginatedData = processedData.slice(
    (currentPage - 1) * itemsPerPage,
    currentPage * itemsPerPage
  );

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === 'asc' ? 'desc' : 'asc',
    }));
  };

  const SortIcon = ({ columnKey }) => {
    if (sortConfig.key !== columnKey) {
      return (
        <svg className="w-4 h-4 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
        </svg>
      );
    }
    return sortConfig.direction === 'asc' ? (
      <svg className="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 15l7-7 7 7" />
      </svg>
    ) : (
      <svg className="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
      </svg>
    );
  };

  const columns = [
    { key: 'filename', label: 'ECIB File', width: 'w-40' },
    { key: 'true_false', label: 'ECIB Result', width: 'w-24' },
    { key: 'cnic', label: 'CNIC', width: 'w-40' },
    { key: 'customer_name', label: 'ECIB Name', width: 'w-40' },
    { key: 'verisys_name', label: 'Verisys Name', width: 'w-40' },
    { key: 'verisys_status', label: 'Verisys', width: 'w-28' },
    { key: 'current_overdue', label: 'Overdue', width: 'w-20' },
    { key: 'times_overdue', label: 'Times OD', width: 'w-24' },
    { key: 'writeoff_amount', label: 'Write-off', width: 'w-28' },
    { key: 'total_loans', label: 'Loans', width: 'w-20' },
  ];

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="p-4 bg-gray-50 border-b border-gray-200 flex flex-wrap items-center justify-between gap-4">
        {/* Search */}
        <div className="relative">
          <input
            type="text"
            placeholder="Search by filename, CNIC, or name..."
            value={searchTerm}
            onChange={(e) => {
              setSearchTerm(e.target.value);
              setCurrentPage(1);
            }}
            className="pl-10 pr-4 py-2 w-64 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          />
          <svg
            className="absolute left-3 top-2.5 w-4 h-4 text-gray-400"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
        </div>

        {/* Filter buttons */}
        <div className="flex items-center space-x-2">
          <span className="text-sm text-gray-600">Filter:</span>
          <button
            onClick={() => {
              setFilter('all');
              setCurrentPage(1);
            }}
            className={`px-3 py-1 text-sm rounded-full transition-colors ${
              filter === 'all'
                ? 'bg-blue-600 text-white'
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            All ({results.length})
          </button>
          <button
            onClick={() => {
              setFilter('true');
              setCurrentPage(1);
            }}
            className={`px-3 py-1 text-sm rounded-full transition-colors ${
              filter === 'true'
                ? 'bg-green-600 text-white'
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            TRUE ({results.filter((r) => r.true_false === 'TRUE').length})
          </button>
          <button
            onClick={() => {
              setFilter('false');
              setCurrentPage(1);
            }}
            className={`px-3 py-1 text-sm rounded-full transition-colors ${
              filter === 'false'
                ? 'bg-red-600 text-white'
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            FALSE ({results.filter((r) => r.true_false === 'FALSE').length})
          </button>
        </div>

        {/* Results count */}
        <div className="text-sm text-gray-500">
          Showing {paginatedData.length} of {processedData.length} results
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  onClick={() => handleSort(col.key)}
                  className={`${col.width} px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:bg-gray-100 select-none`}
                >
                  <div className="flex items-center space-x-1">
                    <span>{col.label}</span>
                    <SortIcon columnKey={col.key} />
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {paginatedData.map((row, index) => (
              <tr
                key={`${row.filename}-${index}`}
                className={`hover:bg-blue-50 transition-colors ${
                  row.true_false === 'TRUE' ? 'bg-green-50/30' : ''
                }`}
              >
                <td className="px-4 py-3 text-sm text-gray-900 truncate max-w-xs" title={row.filename}>
                  {row.filename || '-'}
                </td>
                <td className="px-4 py-3">
                  {row.true_false ? (
                    <span
                      className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                        row.true_false === 'TRUE'
                          ? 'bg-green-100 text-green-800'
                          : 'bg-red-100 text-red-800'
                      }`}
                    >
                      {row.true_false}
                    </span>
                  ) : (
                    <span className="text-gray-400">-</span>
                  )}
                </td>
                <td className="px-4 py-3 text-sm text-gray-900 font-mono">
                  {row.cnic || '-'}
                </td>
                <td className="px-4 py-3 text-sm text-gray-900 truncate max-w-xs" title={row.customer_name}>
                  {row.customer_name || '-'}
                </td>
                <td className="px-4 py-3 text-sm text-gray-900 truncate max-w-xs" title={row.verisys_name}>
                  {row.verisys_name || '-'}
                </td>
                <td className="px-4 py-3">
                  {row.verisys_status ? (
                    <span
                      className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                        row.verisys_status === 'VERIFIED'
                          ? 'bg-blue-100 text-blue-800'
                          : 'bg-orange-100 text-orange-800'
                      }`}
                    >
                      {row.verisys_status}
                    </span>
                  ) : (
                    <span className="text-gray-400">-</span>
                  )}
                </td>
                <td className="px-4 py-3 text-sm text-center">
                  {row.current_overdue === 'Y' ? (
                    <span className="text-red-600 font-semibold">Y</span>
                  ) : row.current_overdue === 'N' ? (
                    <span className="text-green-600 font-semibold">N</span>
                  ) : (
                    '-'
                  )}
                </td>
                <td className="px-4 py-3 text-sm text-gray-900 text-center">
                  {row.times_overdue != null && row.times_overdue > 0 ? (
                    <span className="text-red-600 font-semibold">{row.times_overdue}</span>
                  ) : (
                    row.times_overdue ?? '-'
                  )}
                </td>
                <td className="px-4 py-3 text-sm text-gray-900">
                  {row.writeoff_amount != null
                    ? row.writeoff_amount.toLocaleString()
                    : '-'}
                </td>
                <td className="px-4 py-3 text-sm text-gray-900 text-center">
                  {row.total_loans ?? '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="p-4 bg-gray-50 border-t border-gray-200 flex items-center justify-between">
          <button
            onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
            disabled={currentPage === 1}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Previous
          </button>
          
          <div className="flex items-center space-x-2">
            {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
              let pageNum;
              if (totalPages <= 5) {
                pageNum = i + 1;
              } else if (currentPage <= 3) {
                pageNum = i + 1;
              } else if (currentPage >= totalPages - 2) {
                pageNum = totalPages - 4 + i;
              } else {
                pageNum = currentPage - 2 + i;
              }
              
              return (
                <button
                  key={pageNum}
                  onClick={() => setCurrentPage(pageNum)}
                  className={`w-8 h-8 text-sm font-medium rounded-lg ${
                    currentPage === pageNum
                      ? 'bg-blue-600 text-white'
                      : 'text-gray-700 hover:bg-gray-100'
                  }`}
                >
                  {pageNum}
                </button>
              );
            })}
            {totalPages > 5 && currentPage < totalPages - 2 && (
              <>
                <span className="text-gray-400">...</span>
                <button
                  onClick={() => setCurrentPage(totalPages)}
                  className="w-8 h-8 text-sm font-medium text-gray-700 rounded-lg hover:bg-gray-100"
                >
                  {totalPages}
                </button>
              </>
            )}
          </div>
          
          <button
            onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
            disabled={currentPage === totalPages}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
};

export default ResultsTable;
