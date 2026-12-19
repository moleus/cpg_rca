use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use ReportChannels qw(terms channels target_terms contains_terms);

my $report=<<'END';
Description mentions the INSTALL_DIR only here.
01:02:03 ERROR failure in TaskRunner
Caused by: org.example.BadStateException: could not read user settings
    at org.example.ConnectionPool.openSocket(ConnectionPool.java:42)
Some frames may be missing.
END
my ($counts,$q)=channels($report);
is_deeply($counts,[1,1,1],'channels');
my $terms=target_terms('source/TaskRunner.java:22-27 getInstallDir');
is_deeply($terms->[0],{install=>1,dir=>1},'method name');
is_deeply($terms->[1],{task=>1,runner=>1},'class stem');
for my $pair (['taskRunner',0],['user_settings',1],['openSocket',2],['getInstallDir',3]) {
    my ($name,$first)=@$pair;
    my $target=terms($name);
    is_deeply([map {contains_terms($_,$target)} @$q],[map {($_>=$first)?1:0} 0..3],$name);
}
ok(!contains_terms($q->[3],terms('getDir')),'one term rejected');
ok(!contains_terms($q->[3],terms('get')),'empty rejected');
is_deeply((channels(undef))[0],[0,0,0],'missing');
done_testing;
