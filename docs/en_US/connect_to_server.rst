.. _connect_to_server:

**************************
`Connect to Server`:index:
**************************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 6 of 6 labels and names this page puts in emphasis or literal text are present in the application's source. A label's presence in the source does not show that the screen is as described; the page was not compared with the running interface. This is inherited pgAdmin reference text, over a year old.*

Use the *Connect to Server* dialog to authenticate with a defined server and
access the objects stored on the server through the pgAdmin tree control. To
access the dialog, right click on the server name in the *pgAdmin* tree control,
and select *Connect Server...* from the context menu.

.. image:: images/connect_to_server.png
    :alt: Connect to server dialog
    :align: center

Provide authentication information for the selected server:

 * Use the *Password* field to provide the password of the user that is
   associated with the defined server.
 * Check the box next to *Save Password* to instruct the server to save the
   password for future connections; if you save the password, you will not be
   prompted when reconnecting to the database server with this server
   definition.

When using SSH Tunneling, the *Connect to Server* dialog will prompt for the SSH
Tunnel and Database server passwords if not already saved.

.. image:: images/connect_to_tunneled_server.png
    :alt: Connect to server dialog
    :align: center

Provide authentication information for the selected server:

 * Use the *Password* field to provide the password of the user that is
   associated with the defined server.
 * Check the box next to respective *Save Password* to instruct the server to
   save the password for future connections; if you save the password, you will
   not be prompted when reconnecting to the database server with this server
   definition.

The pgAdmin client displays a message in a green status bar in the lower right
corner when the server connects successfully.

If you receive an error message while attempting a connection, verify that your
network is allowing the pgAdmin host and the host of the database server to
communicate. For detailed information about a specific error message, please see
the :ref:`Connection Error <connect_error>` help page.

To review or modify connection details, right-click on the name of the server,
and select *Properties...* from the context menu.
