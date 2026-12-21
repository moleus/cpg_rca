use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json);
use File::Path qw(make_path);

my ($cache, $manifest, @pick)=@ARGV;
die "expected cache and pin file" unless defined $manifest;
my $pins=load_json($manifest);
make_path($cache);
$ENV{GIT_TERMINAL_PROMPT}=0;
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
$|=1;
for my $prefix (@pick ? @pick : sort keys %$pins) {
    die $prefix unless exists $pins->{$prefix};
    my ($repo,$sha)=@{$pins->{$prefix}};
    die $prefix unless $repo =~ /\A[A-Za-z0-9][A-Za-z0-9_.-]*\z/ && $sha =~ /\A[a-f0-9]{40}\z/;
    my $d="$cache/$repo.git";
    my $url="https://github.com/apache/$repo.git";
    my @git=('git','-C',$d,'-c','url.https://github.com/apache/.insteadOf=https://github.com/apache/',
        '-c','http.version=HTTP/1.1','-c','http.lowSpeedLimit=100','-c','http.lowSpeedTime=45','-c','pack.threads=1');
    unless (-e $d) {
        system('git','init','-q','--bare',$d)==0 or die $d;
        system(@git,'remote','add','origin',$url)==0 or die $d;
        system(@git,'config','remote.origin.promisor','true')==0 or die $d;
        system(@git,'config','remote.origin.partialclonefilter','blob:none')==0 or die $d;
    }
    open my $info,'-|',@git,'rev-parse','--is-bare-repository','--is-shallow-repository' or die $d;
    my @facts=<$info>;
    close $info && join('',@facts) eq "true\nfalse\n" or die "expected full bare history $d";
    open my $verify,'-|',@git,'rev-parse','--quiet','--verify',"$sha^{commit}" or die $d;
    my $found=<$verify>;
    if (!close $verify) {
        die "check $repo" if defined $found || $? != 256;
        system(@git,'fetch','--no-tags','--no-auto-maintenance','--filter=blob:none',$url,
            "$sha:refs/atlas/pins/$sha")==0 or die "fetch $repo";
    } else {
        die "mismatched hash $repo" unless $found eq "$sha\n";
    }
    system(@git,'cat-file','-e',"$sha^{tree}")==0 or die $repo;
    print "$prefix $repo $sha\n";
}
