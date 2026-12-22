use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use ApacheFields qw(load_json log_lines production stamp digest);
use Time::HiRes qw(sleep);

my ($cache,$output)=@ARGV;
die "expected cache and optional additional pairs" unless @ARGV==1 || @ARGV==2;
my $pairs;
if (defined $output) {
    open $pairs,'>',$output or die $!;
    print $pairs "issue,repo,fields_sha256,links,strict,logs,parent,fix,files\n";
}
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $pins=load_json('nineteenth.json');
my %seen;
print "issue,former,verified,current_refs,all_refs,chronological,production_change\n";
for my $row (rows("$cache/project-keys")) {
    my $k=$row->{prefix};
    my @keys=split / /,$row->{keys};
    die $k unless exists $pins->{$k} && !$seen{$k}++ && grep {$_ eq $k} @keys;
    next if @keys==1;
    die $k if @keys!=2 || grep {!/^[A-Z][A-Z0-9]+$/} @keys;
    my ($former)=grep {$_ ne $k} @keys;
    my ($repo,$id)=@{$pins->{$k}};
    my @git=('git','-C',"$cache/$repo.git");
    open my $h,'-|',@git,'log','--no-merges','--format=%H %P %ct %s',$id or die $!;
    my (%current,%joint,%changed);
    while (<$h>) {
        my ($fix,$parent,$t,$s)=split / /,$_,4;
        next unless defined $s && $parent=~/^[0-9a-f]{40}$/ && $s!~/\brevert(?:ed|s|ing)?\b/i;
        my (%old,%new);
        while ($s=~/(?<![A-Z0-9])($k|$former)-(\d+)\b/ig) {
            if (uc($1) eq $k) { $new{$2}=1 } else { $old{$2}=1 }
        }
        my %both=(%new,%old);
        ++$current{(keys %new)[0]} if keys(%new)==1;
        if (keys(%both)==1) {
            push @{$joint{(keys %both)[0]}},[$fix,$parent,$t];
        }
        $changed{$_}=1 for keys %old;
    }
    close $h or die $k;
    for my $file (sort glob "$cache/jira/$k/*.json") {
        for my $r (@{load_json($file)->{issues}}) {
            my $logs=log_lines($r->{fields}{description});
            next unless $logs;
            my ($suffix)=$r->{key}=~/^\Q$k\E-(\d+)$/;
            my $old="$former-$suffix";
            my $ok='';
            my $n=$joint{$suffix}//[];
            if ($changed{$suffix}) {
                my $check="$cache/provenance/$old.json";
                unless (-f $check) {
                    system('curl','-fsSL','--max-time','35','--retry','3',
                        "https://issues.apache.org/jira/rest/api/2/issue/$old?fields=project",'-o',"$check.part")==0 or die $old;
                    sleep 1;
                    my $x=load_json("$check.part");
                    die $old unless exists $x->{id};
                    rename "$check.part",$check or die $!;
                }
                my $x=load_json($check);
                $ok=0+($x->{id} eq $r->{id} && $x->{key} eq $r->{key} && $x->{fields}{project}{id} eq $row->{id});
                die "unverified $old" unless $ok;
            }
            my ($chrono,$prod)=('','');
            if (@$n==1) {
                my ($fix,$parent,$time)=@{$n->[0]};
                $chrono=0+($time>=stamp($r->{fields}{created}));
                if ($chrono) {
                    open my $diff,'-|',@git,'diff-tree','--no-commit-id','--no-renames','--diff-filter=M','-r','-z','--name-only',$parent,$fix or die $!;
                    my $files=0;
                    {
                        local $/="\0";
                        while (<$diff>) { chomp; ++$files if production($_,'nineteenth') }
                    }
                    close $diff or die $old;
                    $prod=0+!!$files;
                    if ($pairs && $files && $ok && !$current{$suffix}) {
                        print $pairs join(',',$r->{key},$repo,digest($r->{fields}),1,1,$logs,$parent,$fix,$files),"\n";
                    }
                }
            }
            print join(',',$r->{key},$changed{$suffix}?$old:'',$ok,$current{$suffix}//0,scalar @$n,$chrono,$prod),"\n";
        }
    }
}
die 'keys' unless keys(%seen)==keys(%$pins);
if ($pairs) {close $pairs or die $!}
