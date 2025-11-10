import { useState, useEffect, useRef } from "react";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { toast } from "sonner";
import { MessageCircle, Send, Plus, Search, Users, LogOut, Paperclip, Image as ImageIcon, X } from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export const ChatPage = ({ user, onLogout }) => {
  const [conversations, setConversations] = useState([]);
  const [selectedConversation, setSelectedConversation] = useState(null);
  const [messages, setMessages] = useState([]);
  const [messageInput, setMessageInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [isNewChatOpen, setIsNewChatOpen] = useState(false);
  const [newChatType, setNewChatType] = useState("direct");
  const [selectedUsers, setSelectedUsers] = useState([]);
  const [groupName, setGroupName] = useState("");
  const [uploadingFile, setUploadingFile] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);
  const pollIntervalRef = useRef(null);

  const token = localStorage.getItem('token');
  const axiosConfig = {
    headers: { Authorization: `Bearer ${token}` }
  };

  // Fetch conversations
  const fetchConversations = async () => {
    try {
      const response = await axios.get(`${API}/conversations`, axiosConfig);
      setConversations(response.data);
    } catch (error) {
      console.error("Error fetching conversations:", error);
    }
  };

  // Fetch messages
  const fetchMessages = async (conversationId) => {
    try {
      const response = await axios.get(`${API}/messages/${conversationId}`, axiosConfig);
      setMessages(response.data);
      scrollToBottom();
    } catch (error) {
      console.error("Error fetching messages:", error);
    }
  };

  // Poll for new messages
  const pollMessages = async (conversationId) => {
    try {
      const lastMessage = messages[messages.length - 1];
      const after = lastMessage ? lastMessage.timestamp : undefined;
      
      const response = await axios.get(
        `${API}/messages/poll/${conversationId}${after ? `?after=${after}` : ''}`,
        axiosConfig
      );
      
      if (response.data.length > 0) {
        setMessages(prev => [...prev, ...response.data]);
        scrollToBottom();
        // Refresh conversations to update last message
        fetchConversations();
      }
    } catch (error) {
      console.error("Error polling messages:", error);
    }
  };

  // Search users
  const handleSearch = async (query) => {
    setSearchQuery(query);
    if (query.length < 2) {
      setSearchResults([]);
      return;
    }

    try {
      const response = await axios.get(`${API}/users/search?q=${query}`, axiosConfig);
      setSearchResults(response.data);
    } catch (error) {
      console.error("Error searching users:", error);
    }
  };

  // Create conversation
  const handleCreateConversation = async () => {
    if (selectedUsers.length === 0) {
      toast.error("Please select at least one user");
      return;
    }

    if (newChatType === "group" && !groupName.trim()) {
      toast.error("Please enter a group name");
      return;
    }

    try {
      const response = await axios.post(
        `${API}/conversations`,
        {
          type: newChatType,
          name: newChatType === "group" ? groupName : null,
          participant_ids: selectedUsers.map(u => u.id)
        },
        axiosConfig
      );

      setConversations(prev => [response.data, ...prev]);
      setSelectedConversation(response.data);
      setIsNewChatOpen(false);
      setSelectedUsers([]);
      setGroupName("");
      setSearchQuery("");
      setSearchResults([]);
      toast.success("Conversation created!");
    } catch (error) {
      toast.error(error.response?.data?.detail || "Failed to create conversation");
    }
  };

  // Handle file selection
  const handleFileSelect = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
    }
  };

  // Upload file
  const uploadFile = async (file) => {
    const formData = new FormData();
    formData.append('file', file);

    try {
      setUploadingFile(true);
      const response = await axios.post(`${API}/upload`, formData, {
        headers: {
          ...axiosConfig.headers,
          'Content-Type': 'multipart/form-data'
        }
      });
      return response.data;
    } catch (error) {
      toast.error("Failed to upload file");
      return null;
    } finally {
      setUploadingFile(false);
    }
  };

  // Send message
  const handleSendMessage = async (e) => {
    e.preventDefault();
    
    if (!messageInput.trim() && !selectedFile) return;
    if (!selectedConversation) return;

    let fileData = null;
    if (selectedFile) {
      fileData = await uploadFile(selectedFile);
      if (!fileData) return;
    }

    try {
      const response = await axios.post(
        `${API}/messages`,
        {
          conversation_id: selectedConversation.id,
          content: messageInput.trim() || null,
          file_url: fileData?.file_url,
          file_name: fileData?.file_name,
          file_type: fileData?.file_type
        },
        axiosConfig
      );

      setMessages(prev => [...prev, response.data]);
      setMessageInput("");
      setSelectedFile(null);
      scrollToBottom();
      fetchConversations();
    } catch (error) {
      toast.error("Failed to send message");
    }
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    fetchConversations();
  }, []);

  useEffect(() => {
    if (selectedConversation) {
      fetchMessages(selectedConversation.id);
      
      // Start polling
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
      pollIntervalRef.current = setInterval(() => {
        pollMessages(selectedConversation.id);
      }, 2000);
    }

    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, [selectedConversation, messages.length]);

  const toggleUserSelection = (user) => {
    setSelectedUsers(prev => {
      const exists = prev.find(u => u.id === user.id);
      if (exists) {
        return prev.filter(u => u.id !== user.id);
      } else {
        return [...prev, user];
      }
    });
  };

  return (
    <div data-testid="chat-page" className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <div className="w-80 bg-white border-r border-gray-200 flex flex-col">
        {/* Header */}
        <div className="p-4 border-b border-gray-200 bg-gradient-to-r from-indigo-500 to-purple-600">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-3">
              <Avatar>
                <AvatarImage src={user?.avatar} />
                <AvatarFallback>{user?.username?.[0]?.toUpperCase()}</AvatarFallback>
              </Avatar>
              <div>
                <h2 className="font-semibold text-white">{user?.username}</h2>
                <p className="text-xs text-white/80">{user?.email}</p>
              </div>
            </div>
            <Button data-testid="logout-button" variant="ghost" size="icon" onClick={onLogout} className="text-white hover:bg-white/20">
              <LogOut className="h-5 w-5" />
            </Button>
          </div>
        </div>

        {/* New Chat Button */}
        <div className="p-4">
          <Dialog open={isNewChatOpen} onOpenChange={setIsNewChatOpen}>
            <DialogTrigger asChild>
              <Button data-testid="new-chat-button" className="w-full" variant="default">
                <Plus className="mr-2 h-4 w-4" />
                New Chat
              </Button>
            </DialogTrigger>
            <DialogContent data-testid="new-chat-dialog" className="sm:max-w-[500px]">
              <DialogHeader>
                <DialogTitle>Start a New Conversation</DialogTitle>
                <DialogDescription>Search for users to start chatting</DialogDescription>
              </DialogHeader>

              <Tabs value={newChatType} onValueChange={setNewChatType}>
                <TabsList className="grid w-full grid-cols-2">
                  <TabsTrigger data-testid="direct-chat-tab" value="direct">Direct</TabsTrigger>
                  <TabsTrigger data-testid="group-chat-tab" value="group">Group</TabsTrigger>
                </TabsList>

                <div className="mt-4 space-y-4">
                  {newChatType === "group" && (
                    <div className="space-y-2">
                      <Label>Group Name</Label>
                      <Input
                        data-testid="group-name-input"
                        placeholder="Enter group name"
                        value={groupName}
                        onChange={(e) => setGroupName(e.target.value)}
                      />
                    </div>
                  )}

                  <div className="space-y-2">
                    <Label>Search Users</Label>
                    <div className="relative">
                      <Search className="absolute left-3 top-3 h-4 w-4 text-gray-400" />
                      <Input
                        data-testid="user-search-input"
                        placeholder="Search by name or email"
                        className="pl-10"
                        value={searchQuery}
                        onChange={(e) => handleSearch(e.target.value)}
                      />
                    </div>
                  </div>

                  {selectedUsers.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {selectedUsers.map(user => (
                        <div key={user.id} className="flex items-center gap-1 bg-indigo-100 text-indigo-800 px-2 py-1 rounded-full text-sm">
                          {user.username}
                          <button onClick={() => toggleUserSelection(user)} className="hover:bg-indigo-200 rounded-full p-0.5">
                            <X className="h-3 w-3" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  <ScrollArea className="h-48 border rounded-md">
                    {searchResults.length > 0 ? (
                      <div className="p-2 space-y-1">
                        {searchResults.map(user => (
                          <div
                            key={user.id}
                            data-testid={`user-result-${user.id}`}
                            onClick={() => toggleUserSelection(user)}
                            className={`flex items-center gap-3 p-2 rounded-lg cursor-pointer hover:bg-gray-100 ${
                              selectedUsers.find(u => u.id === user.id) ? 'bg-indigo-50' : ''
                            }`}
                          >
                            <Avatar className="h-8 w-8">
                              <AvatarImage src={user.avatar} />
                              <AvatarFallback>{user.username[0].toUpperCase()}</AvatarFallback>
                            </Avatar>
                            <div>
                              <p className="text-sm font-medium">{user.username}</p>
                              <p className="text-xs text-gray-500">{user.email}</p>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : searchQuery.length >= 2 ? (
                      <div className="p-4 text-center text-gray-500">No users found</div>
                    ) : (
                      <div className="p-4 text-center text-gray-500">Start typing to search</div>
                    )}
                  </ScrollArea>
                </div>
              </Tabs>

              <DialogFooter>
                <Button data-testid="create-conversation-button" onClick={handleCreateConversation} disabled={selectedUsers.length === 0}>
                  Create Conversation
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>

        {/* Conversations List */}
        <ScrollArea className="flex-1">
          <div className="p-2 space-y-1">
            {conversations.map(conv => (
              <div
                key={conv.id}
                data-testid={`conversation-${conv.id}`}
                onClick={() => setSelectedConversation(conv)}
                className={`flex items-center gap-3 p-3 rounded-lg cursor-pointer hover:bg-gray-100 ${
                  selectedConversation?.id === conv.id ? 'bg-indigo-50 border-l-4 border-indigo-500' : ''
                }`}
              >
                {conv.type === 'group' ? (
                  <div className="h-10 w-10 rounded-full bg-gradient-to-br from-purple-400 to-indigo-500 flex items-center justify-center">
                    <Users className="h-5 w-5 text-white" />
                  </div>
                ) : (
                  <Avatar>
                    <AvatarImage src={`https://ui-avatars.com/api/?name=${conv.name}`} />
                    <AvatarFallback>{conv.name?.[0]?.toUpperCase()}</AvatarFallback>
                  </Avatar>
                )}
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-sm truncate">{conv.name || 'Unnamed'}</p>
                  <p className="text-xs text-gray-500 truncate">{conv.last_message || 'No messages yet'}</p>
                </div>
              </div>
            ))}
          </div>
        </ScrollArea>
      </div>

      {/* Chat Area */}
      <div className="flex-1 flex flex-col">
        {selectedConversation ? (
          <>
            {/* Chat Header */}
            <div className="h-16 bg-white border-b border-gray-200 flex items-center px-6">
              <div className="flex items-center gap-3">
                {selectedConversation.type === 'group' ? (
                  <div className="h-10 w-10 rounded-full bg-gradient-to-br from-purple-400 to-indigo-500 flex items-center justify-center">
                    <Users className="h-5 w-5 text-white" />
                  </div>
                ) : (
                  <Avatar>
                    <AvatarImage src={`https://ui-avatars.com/api/?name=${selectedConversation.name}`} />
                    <AvatarFallback>{selectedConversation.name?.[0]?.toUpperCase()}</AvatarFallback>
                  </Avatar>
                )}
                <div>
                  <h3 className="font-semibold">{selectedConversation.name}</h3>
                  <p className="text-xs text-gray-500">
                    {selectedConversation.type === 'group' ? `${selectedConversation.participants.length} members` : 'Online'}
                  </p>
                </div>
              </div>
            </div>

            {/* Messages */}
            <ScrollArea className="flex-1 p-6">
              <div className="space-y-4">
                {messages.map(msg => (
                  <div
                    key={msg.id}
                    data-testid={`message-${msg.id}`}
                    className={`flex ${msg.sender_id === user?.id ? 'justify-end' : 'justify-start'}`}
                  >
                    <div className={`max-w-md ${
                      msg.sender_id === user?.id
                        ? 'bg-gradient-to-r from-indigo-500 to-purple-600 text-white'
                        : 'bg-white border border-gray-200'
                    } rounded-2xl px-4 py-2 shadow-sm`}>
                      {selectedConversation.type === 'group' && msg.sender_id !== user?.id && (
                        <p className="text-xs font-semibold mb-1 opacity-80">{msg.sender_name}</p>
                      )}
                      {msg.content && <p className="text-sm">{msg.content}</p>}
                      {msg.file_url && (
                        <div className="mt-2">
                          {msg.file_type === 'image' ? (
                            <img
                              src={`${BACKEND_URL}${msg.file_url}`}
                              alt={msg.file_name}
                              className="max-w-full rounded-lg"
                              style={{ maxHeight: '300px' }}
                            />
                          ) : (
                            <a
                              href={`${BACKEND_URL}${msg.file_url}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="flex items-center gap-2 text-sm underline"
                            >
                              <Paperclip className="h-4 w-4" />
                              {msg.file_name}
                            </a>
                          )}
                        </div>
                      )}
                      <p className={`text-xs mt-1 ${
                        msg.sender_id === user?.id ? 'text-white/70' : 'text-gray-400'
                      }`}>
                        {new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </p>
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>
            </ScrollArea>

            {/* Message Input */}
            <div className="bg-white border-t border-gray-200 p-4 relative z-50">
              {selectedFile && (
                <div className="mb-2 flex items-center gap-2 bg-gray-100 p-2 rounded-lg">
                  <ImageIcon className="h-4 w-4 text-gray-600" />
                  <span className="text-sm text-gray-600 flex-1">{selectedFile.name}</span>
                  <button onClick={() => setSelectedFile(null)} className="text-gray-600 hover:text-gray-800">
                    <X className="h-4 w-4" />
                  </button>
                </div>
              )}
              <form onSubmit={handleSendMessage} className="flex items-center gap-2">
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileSelect}
                  className="hidden"
                  accept="image/*,video/*,audio/*,.pdf,.doc,.docx,.txt"
                />
                <Button
                  data-testid="attach-file-button"
                  type="button"
                  variant="outline"
                  size="icon"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploadingFile}
                >
                  <Paperclip className="h-5 w-5" />
                </Button>
                <Input
                  data-testid="message-input"
                  placeholder="Type a message..."
                  value={messageInput}
                  onChange={(e) => setMessageInput(e.target.value)}
                  className="flex-1"
                  disabled={uploadingFile}
                />
                <Button data-testid="send-message-button" type="submit" size="icon" disabled={(!messageInput.trim() && !selectedFile) || uploadingFile}>
                  <Send className="h-5 w-5" />
                </Button>
              </form>
            </div>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center bg-gray-50">
            <div className="text-center">
              <div className="inline-flex items-center justify-center w-20 h-20 rounded-full bg-gradient-to-br from-indigo-100 to-purple-100 mb-4">
                <MessageCircle className="w-10 h-10 text-indigo-600" />
              </div>
              <h3 className="text-xl font-semibold text-gray-700 mb-2">Welcome to ChatFlow</h3>
              <p className="text-gray-500">Select a conversation or start a new one</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default ChatPage;