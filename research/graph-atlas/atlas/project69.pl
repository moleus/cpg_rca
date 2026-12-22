use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);
use GithubProjection69 qw(projection sources);
use Digest::SHA qw(sha256_hex);
use Fcntl qw(O_CREAT O_EXCL O_WRONLY);
use JSON::PP;

my $verify=@ARGV==4 && $ARGV[0] eq '--verify-only';
shift if $verify;
my ($links,$chosen,$proof,$raw,$mirrors,$out)=@ARGV;
die 'require links, selected, digest table, REST directory, mirrors, fresh private output' unless $verify || (@ARGV==6 && !-e $out);
my $panel=index_by('results/twentythird-screen-full.csv','repo');
my $refs=index_by($links,'issue');
my $checks=index_by($proof,'repo');
my $sel=index_by($chosen,'issue');
my (%groups,%chunks,%targets);
die 'population' unless keys(%$refs)==6625 && keys(%$panel)==18 && keys(%$checks)==18;
for my $l (values %$refs) {
    die 'unknown' unless exists $panel->{$l->{repo}};
    push @{$groups{$l->{repo}}},$l;
}
for my $repo (sort keys %$panel) {
    my $c=$checks->{$repo} or die $repo;
    my $screen=$panel->{$repo};
    my $data='';
    my $selected='';
    for my $l (sort {number($a)<=>number($b)} @{$groups{$repo}}) {
        $data.=join(',',@$l{qw(issue repo parent fix committed)})."\n";
        my $v=delete $sel->{$l->{issue}} or next;
        $selected.=join(',',@$v{qw(issue edited text)})."\n";
        push @{$targets{$repo}},$v;
    }
    die "panel $repo" unless $screen->{eligible} && sha256_hex($data) eq $screen->{sha256};
    die "receipt $repo" unless @{$targets{$repo}//=[]}==$c->{candidates} && sha256_hex($selected) eq $c->{sha256};
}
die 'extra selection' if keys %$sel;
if ($verify) {
    print "repo,candidates\n";
    print join(',',$_,scalar @{$targets{$_}}),"\n" for sort keys %targets;
    exit;
}

sub number {
    my ($l)=@_;
    die 'key' unless $l->{issue}=~/^GH[A-Z0-9]+-([1-9]\d*)$/;
    return $1;
}
sub git {
    my ($repo,@args)=@_;
    open my $h,'-|','git','-C',"$mirrors/$repo.git",@args or die $!;
    local $/;
    my $buf=<$h>;
    close $h or die "$repo missing data";
    return $buf//'';
}
sub write_new {
    my ($file,$buf)=@_;
    sysopen my $f,$file,O_CREAT|O_EXCL|O_WRONLY,0600 or die $!;
    print $f $buf or die $!;
    close $f or die $!;
}
umask 0077;
mkdir $out or die $!;
mkdir "$out/jira" or die $!;
local $ENV{GIT_NO_LAZY_FETCH}=1;
local $ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $pairs="issue,repo,fields_sha256,links,strict,logs,parent,fix,files\n";
my $audit="issue,repo,fields_sha256,raw_sha256,words_sha256,source_sha256,before,after,files\n";
my $page=JSON::PP->new->canonical->ascii;
print "repo,candidates,verified,production_change,no_java\n";
for my $repo (sort keys %targets) {
    my ($used,$other)=(0,0);
    for my $v (@{$targets{$repo}}) {
        my $k=$v->{issue};
        my $l=$refs->{$k};
        my ($p,$f)=@$l{qw(parent fix)};
        my ($record,$a)=projection($l,$v,load_json("$raw/$k.json"));
        die 'parent' unless git($repo,'log','-1','--format=%P %ct',$f,'--') eq "$p $l->{committed}\n";
        my $s=sources(git($repo,'diff-tree','--raw','-z','--no-abbrev','--no-renames','--diff-filter=M',
            '--no-commit-id','-r',$p,$f,'--'));
        $audit.=join(',',$k,$repo,@$a{qw(fields_sha256 raw_sha256 words_sha256)},$s->{source_sha256},
            join(' ',@{$s->{before}}),join(' ',@{$s->{after}}),$s->{files})."\n";
        if (!$s->{files}) { $other++; next }
        my ($prefix)=split /-/,$k;
        push @{$chunks{$prefix}},$record;
        $pairs.=join(',',$k,$repo,$a->{fields_sha256},1,1,$a->{logs},$p,$f,$s->{files})."\n";
        $used++;
    }
    print join(',',$repo,scalar @{$targets{$repo}},$used+$other,$used,$other),"\n";
}
for my $prefix (sort keys %chunks) {
    mkdir "$out/jira/$prefix" or die $!;
    write_new("$out/jira/$prefix/0.json",$page->encode({issues=>$chunks{$prefix}})."\n");
}
write_new("$out/links.csv",$pairs);
write_new("$out/audit.csv",$audit);
