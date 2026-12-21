/**
 * Client HTTP léger pour communiquer avec l'API Flask DigitalBoost.
 */
const API_BASE =
  window.location.protocol === "file:" ||
  ["5500", "5173", "3000", "8080"].includes(window.location.port)
    ? "http://127.0.0.1:5000/api"
    : "/api";

async function requestApi(endpoint, options = {}) {
  const config = {
    headers: { "Content-Type": "application/json" },
    ...options,
  };
  if (config.body && typeof config.body !== "string") {
    config.body = JSON.stringify(config.body);
  }

  const response = await fetch(`${API_BASE}${endpoint}`, config);
  let payload = null;
  try {
    payload = await response.json();
  } catch (_err) {
    payload = null;
  }

  if (!response.ok) {
    const message = payload && payload.erreur ? payload.erreur : `Erreur HTTP ${response.status}`;
    throw new Error(message);
  }
  return payload;
}

window.DigitalBoostAPI = {
  getOptions: () => requestApi("/options"),
  getDashboard: () => requestApi("/dashboard"),

  getClients: () => requestApi("/clients"),
  createClient: (data) => requestApi("/clients", { method: "POST", body: data }),
  updateClient: (id, data) => requestApi(`/clients/${id}`, { method: "PUT", body: data }),
  deleteClient: (id) => requestApi(`/clients/${id}`, { method: "DELETE" }),

  getDemandes: () => requestApi("/demandes"),
  createDemande: (data) => requestApi("/demandes", { method: "POST", body: data }),
  updateDemande: (id, data) => requestApi(`/demandes/${id}`, { method: "PUT", body: data }),
  changeDemandeStatut: (id, statut) =>
    requestApi(`/demandes/${id}/statut`, { method: "PATCH", body: { statut } }),
  convertDemande: (id, data) =>
    requestApi(`/demandes/${id}/campagne`, { method: "POST", body: data }),
  deleteDemande: (id) => requestApi(`/demandes/${id}`, { method: "DELETE" }),

  getCampagnes: () => requestApi("/campagnes"),
  getCampagne: (id) => requestApi(`/campagnes/${id}`),
  createCampagne: (data) => requestApi("/campagnes", { method: "POST", body: data }),
  updateCampagne: (id, data) => requestApi(`/campagnes/${id}`, { method: "PUT", body: data }),
  changeCampagneStatut: (id, statut) =>
    requestApi(`/campagnes/${id}/statut`, { method: "PATCH", body: { statut } }),
  deleteCampagne: (id) => requestApi(`/campagnes/${id}`, { method: "DELETE" }),

  getEmployes: () => requestApi("/employes"),
  getEmploye: (id) => requestApi(`/employes/${id}`),
  createEmploye: (data) => requestApi("/employes", { method: "POST", body: data }),
  updateEmploye: (id, data) => requestApi(`/employes/${id}`, { method: "PUT", body: data }),
  deleteEmploye: (id) => requestApi(`/employes/${id}`, { method: "DELETE" }),

  getTaches: () => requestApi("/taches"),
  createTache: (data) => requestApi("/taches", { method: "POST", body: data }),
  updateTache: (id, data) => requestApi(`/taches/${id}`, { method: "PUT", body: data }),
  changeTacheStatut: (id, statut) =>
    requestApi(`/taches/${id}/statut`, { method: "PATCH", body: { statut } }),
  assignTache: (id, employeId) =>
    requestApi(`/taches/${id}/assigner`, { method: "PATCH", body: { employe_id: employeId } }),
  deleteTache: (id) => requestApi(`/taches/${id}`, { method: "DELETE" }),

  getRapports: () => requestApi("/rapports"),
  createRapport: (data) => requestApi("/rapports", { method: "POST", body: data }),
  deleteRapport: (id) => requestApi(`/rapports/${id}`, { method: "DELETE" }),
};
