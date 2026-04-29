import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { v4 as uuidv4 } from 'uuid';
import { format } from 'date-fns';
import { IndianRupee, ArrowUpRight, ArrowDownRight, Clock, CheckCircle2, XCircle, Loader2 } from 'lucide-react';

const API_URL = 'http://localhost:8000/api/v1';

// For simplicity, we hardcode the first merchant from the seed script.
// In a real app, this would come from authentication.
const MERCHANT_ID = '3e8e19e2-3c1e-451f-bdfa-b15c719e7019'; // We will fetch the first merchant dynamically instead of hardcoding

const formatMoney = (paise) => {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
  }).format(paise / 100);
};

const StatusBadge = ({ status }) => {
  const styles = {
    PENDING: 'bg-yellow-100 text-yellow-800 border-yellow-200',
    PROCESSING: 'bg-blue-100 text-blue-800 border-blue-200',
    COMPLETED: 'bg-green-100 text-green-800 border-green-200',
    FAILED: 'bg-red-100 text-red-800 border-red-200',
  };

  const icons = {
    PENDING: <Clock className="w-3 h-3 mr-1" />,
    PROCESSING: <Loader2 className="w-3 h-3 mr-1 animate-spin" />,
    COMPLETED: <CheckCircle2 className="w-3 h-3 mr-1" />,
    FAILED: <XCircle className="w-3 h-3 mr-1" />,
  };

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${styles[status]}`}>
      {icons[status]}
      {status}
    </span>
  );
};

function App() {
  const [merchant, setMerchant] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [amount, setAmount] = useState('');
  const [bankAccount, setBankAccount] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const fetchMerchant = async () => {
    try {
      // Get merchants list and pick the first one
      const listRes = await axios.get(`${API_URL}/merchants/`);
      if (listRes.data.length > 0) {
        const selectedMerchant = listRes.data[0];
        setMerchant(selectedMerchant);
        
        // Fetch transactions for this merchant
        const txRes = await axios.get(`${API_URL}/merchants/${selectedMerchant.id}/transactions/`);
        setTransactions(txRes.data);
      }
    } catch (err) {
      console.error('Failed to fetch data:', err);
      setError('Failed to connect to the server.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMerchant();
    // Poll every 3 seconds for updates
    const interval = setInterval(fetchMerchant, 3000);
    return () => clearInterval(interval);
  }, []);

  const handlePayout = async (e) => {
    e.preventDefault();
    if (!amount || !bankAccount) return;

    const amountPaise = Math.round(parseFloat(amount) * 100);
    if (amountPaise <= 0) {
      setError('Amount must be greater than 0');
      return;
    }

    if (amountPaise > merchant.balances.available_balance) {
      setError('Insufficient available balance');
      return;
    }

    setSubmitting(true);
    setError('');

    const idempotencyKey = uuidv4();

    try {
      await axios.post(
        `${API_URL}/payouts/`,
        {
          merchant_id: merchant.id,
          amount_paise: amountPaise,
          bank_account_id: bankAccount,
        },
        {
          headers: {
            'Idempotency-Key': idempotencyKey,
          },
        }
      );
      
      setAmount('');
      setBankAccount('');
      // Optimistically fetch to show new transaction immediately
      fetchMerchant();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to submit payout');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !merchant) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 p-6 md:p-12">
      <div className="max-w-6xl mx-auto space-y-8">
        
        <header>
          <h1 className="text-3xl font-bold text-gray-900 tracking-tight">Playto Pay Engine</h1>
          <p className="text-gray-500 mt-1">Merchant Dashboard: {merchant?.name}</p>
        </header>

        {error && (
          <div className="bg-red-50 border-l-4 border-red-500 p-4 rounded-md">
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
            <h3 className="text-sm font-medium text-gray-500 mb-1">Total Balance</h3>
            <p className="text-3xl font-semibold text-gray-900">
              {formatMoney(merchant?.balances?.total_balance || 0)}
            </p>
          </div>
          <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
            <h3 className="text-sm font-medium text-gray-500 mb-1">Available Balance</h3>
            <p className="text-3xl font-semibold text-green-600">
              {formatMoney(merchant?.balances?.available_balance || 0)}
            </p>
          </div>
          <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
            <h3 className="text-sm font-medium text-gray-500 mb-1">Held Balance (Processing)</h3>
            <p className="text-3xl font-semibold text-yellow-600">
              {formatMoney(merchant?.balances?.held_balance || 0)}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          
          <div className="lg:col-span-1">
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
              <div className="p-6 border-b border-gray-100">
                <h2 className="text-lg font-semibold text-gray-900">Request Payout</h2>
              </div>
              <div className="p-6">
                <form onSubmit={handlePayout} className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Amount (INR)</label>
                    <div className="relative">
                      <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                        <IndianRupee className="h-4 w-4 text-gray-400" />
                      </div>
                      <input
                        type="number"
                        step="0.01"
                        required
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        className="pl-10 block w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm border py-2 px-3"
                        placeholder="0.00"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Bank Account ID</label>
                    <input
                      type="text"
                      required
                      value={bankAccount}
                      onChange={(e) => setBankAccount(e.target.value)}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm border py-2 px-3"
                      placeholder="e.g. acct_123456"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={submitting || merchant?.balances?.available_balance === 0}
                    className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:bg-indigo-300 disabled:cursor-not-allowed transition-colors"
                  >
                    {submitting ? 'Processing...' : 'Withdraw Funds'}
                  </button>
                </form>
              </div>
            </div>
          </div>

          <div className="lg:col-span-2">
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
              <div className="p-6 border-b border-gray-100 flex justify-between items-center">
                <h2 className="text-lg font-semibold text-gray-900">Transaction Ledger</h2>
                <div className="flex items-center text-xs text-gray-500">
                  <span className="relative flex h-2 w-2 mr-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75"></span>
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500"></span>
                  </span>
                  Live Updates
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Type</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Amount</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Date</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Account</th>
                    </tr>
                  </thead>
                  <tbody className="bg-white divide-y divide-gray-200">
                    {transactions.map((tx) => (
                      <tr key={tx.id} className="hover:bg-gray-50 transition-colors">
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="flex items-center">
                            {tx.type === 'CREDIT' ? (
                              <ArrowDownRight className="w-4 h-4 text-green-500 mr-2" />
                            ) : (
                              <ArrowUpRight className="w-4 h-4 text-red-500 mr-2" />
                            )}
                            <span className="text-sm font-medium text-gray-900">{tx.type}</span>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`text-sm font-semibold ${tx.type === 'CREDIT' ? 'text-green-600' : 'text-gray-900'}`}>
                            {tx.type === 'CREDIT' ? '+' : '-'}{formatMoney(tx.amount_paise)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <StatusBadge status={tx.status} />
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                          {format(new Date(tx.created_at), 'MMM d, yyyy HH:mm:ss')}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 font-mono">
                          {tx.bank_account_id || '-'}
                        </td>
                      </tr>
                    ))}
                    {transactions.length === 0 && (
                      <tr>
                        <td colSpan="5" className="px-6 py-12 text-center text-gray-500">
                          No transactions found.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}

export default App;
