# Piloto web do Kombito

Serviço Python para o piloto privado. O arquivo render.yaml na raiz configura a publicação no Render pela branch piloto-web. O serviço usa as variáveis TURSO_DATABASE_URL, TURSO_AUTH_TOKEN e KOMBITO_PASSWORD. Configure os valores no painel de hospedagem. O usuário HTTP é kombito. Use uma senha exclusiva e aleatória de pelo menos 24 caracteres. O Render informa a URL HTTPS ao serviço. Em outro provedor, defina KOMBITO_PUBLIC_URL além da porta PORT.

Na primeira inicialização, o serviço cria kombito_web_estado e kombito_web_etiquetas no Turso informado e importa insumos, pratos, fichas, rendimentos e vendas existentes. Os registros da versão antiga ficam em suas tabelas originais. A versão web mantém seus próprios registros no mesmo banco. A importação ocorre uma vez. Operações posteriores do app antigo não entram automaticamente na versão web.

Antes de direcionar pedidos reais ao piloto, confira os cadastros e faça as primeiras operações de teste. Use a tela em outro dispositivo para conferir que os dados persistem. Se a operação voltar ao app antigo, concilie as vendas registradas na versão web. O acesso compartilhado deste piloto deve ser substituído por usuários individuais antes do uso comercial.
