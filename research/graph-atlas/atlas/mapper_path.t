use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use Digest::SHA qw(sha1_hex);
use ReportFields qw(fields);
use ApacheFields qw(digest log_lines);

my $issues=index_by('results/continuations.csv','issue');
is(scalar keys %$issues,337);
is(scalar(grep {$_->{hash_lines}} values %$issues),1);
my $k='GUACAMOLE-942';
my $r=$issues->{$k};
is_deeply([@$r{qw(lines hash_lines adjacent resources accepted_resources files interfaces resolved)}],[1,6,6,1,0,3,1,1]);
my $p=index_by('results/twentieth-pairs.csv','issue')->{$k};
my $root=$ENV{TWENTIETH_INPUTS};
SKIP: {
    skip 'requires pinned source inputs',1 unless $root;
    subtest 'source lineage' => sub {
        my $f=fields($root,$k);
        is(digest($f),$p->{fields_sha256});
        my @logs=log_lines($f->{description});
        is(scalar @logs,1);
        like($logs[0],qr/RESTExceptionMapper/);
        my ($xml)=$f->{description}=~m{### The error may exist in ([\w/]+\.xml)};
        is($xml,'org/apache/guacamole/auth/jdbc/connection/ConnectionMapper.xml');
        my $git="$root/$p->{repo}.git";
        $ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
        my $get=sub {
            my ($path,$sha)=@_;
            open my $h,'-|','git','-C',$git,'cat-file','blob',"$p->{parent}:$path" or die $!;
            local $/;
            my $body=<$h>;
            close $h or die $path;
            is(sha1_hex('blob '.length($body)."\0".$body),$sha);
            return $body;
        };
        my $base='extensions/guacamole-auth-jdbc/modules/guacamole-auth-jdbc-';
        my $java=$base.'base/src/main/java/org/apache/guacamole/auth/jdbc/';
        my $mapper=$get->($java.'connection/ConnectionMapper.java','3cd542fd2d37757065f6e76cbab12ce2fcd120de');
        like($mapper,qr/interface ConnectionMapper extends ModeledDirectoryObjectMapper<ConnectionModel>/);
        my $iface=$get->($java.'base/ModeledDirectoryObjectMapper.java','8ff0cc1c7f4db988f165c6764752e09aab552b40');
        like($iface,qr/selectReadable\(\@Param\("user"\) UserModel user,\s*\@Param\("identifiers"\) Collection<String> identifiers,/);
        my $caller=$get->($java.'tunnel/AbstractGuacamoleTunnelService.java','383ef3a9b4cf9a078dc8aa4eb9e416415b5708e1');
        like($caller,qr/private ConnectionMapper connectionMapper;/);
        my @lines=split /\n/,$caller;
        like($lines[626],qr/records = activeTunnels\.values\(\)/);
        like($lines[627],qr/records\.isEmpty\(\)/);
        like($lines[638],qr/identifiers\.add\(record\.getConnection\(\)\.getIdentifier\(\)\)/);
        like($lines[642],qr/connectionMapper\.selectReadable\(/);
        like($lines[643],qr/identifiers,/);
        my %db=(mysql=>'391e90d304012a093058ab26b6c3dcfb3600c9e5',
                postgresql=>'859cec53eab08c687f04f46358f3c098b12cffd6',
                sqlserver=>'54cb575c0645061af4610d03c44a17ef9555b4f4');
        for my $dialect(sort keys %db){
            my $data=$get->("$base$dialect/src/main/resources/$xml",$db{$dialect});
            like($data,qr/<mapper namespace="org\.apache\.guacamole\.auth\.jdbc\.connection\.ConnectionMapper"/);
            my ($body)=$data=~m{<select id="selectReadable".*?>(.*?)</select>}s;
            like($body,qr/<foreach collection="identifiers"/);
        }
        done_testing();
    };
}
done_testing();
